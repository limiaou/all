import os
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
import db_Connector as dbc
from langchain.tools import tool



# 配置API密钥（需先在环境变量中设置DASHSCOPE_API_KEY）
model = ChatOpenAI(
    model="qwen-plus",  # 可选qwen-turbo、qwen-plus等
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key='sk-bd57e9a453fd4b1e9eb491d67fe8d513',
    temperature=0.5
)
agent = create_agent(model)

result = agent.invoke({
    "messages": [
        {"role": "user", "content": "请查询数据库test的表test_table的所有数据"},
        {"role": "assistant", "content": "请使用数据库连接器来查询数据库test的表test_table的所有数据。"},
        {"role": "user", "content": "请使用数据库连接器来查询数据库test的表test_table的所有数据。"},
    ],
    "tools": [create_database_connector]
})
print(result['output'])
