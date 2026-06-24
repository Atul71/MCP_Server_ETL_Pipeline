from dotenv import load_dotenv
import os
import asyncio
import requests
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import AsyncOpenAI
from loguru import logger
import sys
import json

load_dotenv()
API_KEY = os.getenv("NAVIGATOR_API_KEY")
API_URL = "https://api.ai.it.ufl.edu"
client = AsyncOpenAI(
    api_key = API_KEY,
    base_url=API_URL
)


def mcp_tools_to_openai_format(tools: list) -> list[dict]:
    """Translate MCP tools into format LLM can understand"""
    openai_tools = []
    for tool in tools:
        schema = tool.inputSchema if tool.inputSchema else {"type": "object", "properties": {}}
        openai_tools.append({
            "type" : "function",
            "function" : {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": schema,
            },
        })
    return openai_tools

async def call_navigator_api(message: list[dict], tools: list[dict]):
    """Sends current conversation and tool list to NavigatorAPI"""
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=message,
        tools=tools,
        temperature=0.7
    )

    return response.model_dump()

async def run_pipeline():
    #here sys.executables signifies absolute path of python for that particular project
    server_configs = {
        "extract": StdioServerParameters(command=sys.executable, args=["servers/extract_server.py"]),
        "transform": StdioServerParameters(command=sys.executable, args=["servers/transform_server.py"]),
        "load": StdioServerParameters(command=sys.executable, args=["servers/load_server.py"])
    }
    logger.info("Initialize MCP Server")
    async with AsyncExitStack() as stack:
        
        tool_to_session = {}
        all_mcp_tools = []
        resource_context = ""

        logger.info("Connecting to MCP servers")
        
        for name, params in server_configs.items():
            
            stdio_transport = await stack.enter_async_context(stdio_client(params))
            read, write = stdio_transport
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()

            # Fetch schema resource from extract server so we can send it to the LLM
            res_response = await session.list_resources()
            for res in res_response.resources:
                if res.uri == "schema://incidents":
                    content = await session.read_resource(res.uri)
                    schema_text = ""
                    if content.contents:
                        schema_text = getattr(content.contents[0], "text", "") or str(content.contents[0])
                    resource_context += f"\n\nDATA SCHEMA (from {res.uri}):\n{schema_text}"
                    logger.info(f"Loaded resource: {res.uri}")

            response = await session.list_tools()
            for tool in response.tools:
                
                tool_to_session[tool.name] = session
            all_mcp_tools.extend(mcp_tools_to_openai_format(response.tools))

            
            logger.info("Successfully connected")

        system_content = """You are a data engineer assistant with access to MCP tools for data extraction,
transformation, and loading. Process the Gainesville crime data by:
1. First, check the schema and fetch a sample of data
2. Identify any data quality issues
3. Clean and transform the data appropriately
4. Load it into the database
5. Generate a summary report
Use the available tools to complete each step. Explain your decisions.

CRITICAL: To save tokens, do not call fetch_incidents multiple times; one fetch can be more than enough. We can hit the context limit easily
Make sure that you dont call way too much data LLM has tendency to hallucinate
"""
        if resource_context:
            system_content += resource_context

        messages = [
                {"role": "system", "content": system_content},
                {
                    "role":"user",
                    "content": "Please run the full ETL: fetch data, clean it, detect anomalies, and save it."
                }
        ]

        while True:
            response = await client.chat.completions.create(
                model="gpt-oss-120b",
                messages=messages,
                tools=all_mcp_tools,
                tool_choice="auto"
            )

            response_message = response.choices[0].message
            messages.append(response_message)

            if not response_message.tool_calls:
                logger.success("Pipeline orchestration complete!")
                print(f"Final response from LLM: {response_message.content}")
                break
            #num = 1
            for tool_call in response_message.tool_calls:
                tool_name = tool_call.function.name
               # print(num)
               # num+=1
                try:
                    tool_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError as e:
                    logger.error(f"LLM sent malformed JSON for tool {tool_name}: {e}")
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": f"Error: Your tool call was malformed. Please try again with a smaller subset of data or check your JSON syntax."
                    })
                    continue
                logger.info(f"LLM calling tool: {tool_name}")
                
                if tool_name in tool_to_session:
                    session = tool_to_session[tool_name]                    
                    result = await session.call_tool(tool_name, arguments=tool_args)                   
                    result_text = result.content[0].text if result.content else "Success"                
                    messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": tool_name,
                            "content": result_text
                        })
                else:
                    logger.error(f"Tool {tool_name} not found in registry.")
                    messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": tool_name,
                            "content": f"Error: Tool {tool_name} not found."
                        })

if __name__ == "__main__":
    try:
        asyncio.run(run_pipeline())
    except KeyboardInterrupt:
        logger.info("Pipeline stopped by user.")