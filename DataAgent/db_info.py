# agent.py
import re
import os
from langchain_openai import ChatOpenAI
from langchain.agents import create_sql_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain.tools import tool
import db_Connector as dbc

# 初始化本地存储管理器
local_storage = dbc.local_storage_manager

@tool
def extract_and_store_db_info(user_input: str):
    """
    从用户自然语言输入中提取数据库信息并存储到本地
    
    Args:
        user_input: 用户的自然语言输入
        
    Returns:
        dict: 提取结果和存储状态
    """
    # 使用正则表达式提取数据库信息
    db_info = {}
    
    # 提取数据库类型
    db_types = ['mysql', 'postgresql', 'mongodb', 'sqlite', 'oracle', 'sqlserver']
    for db_type in db_types:
        if db_type in user_input.lower():
            db_info['db_type'] = db_type
            break
    else:
        db_info['db_type'] = 'mysql'  # 默认类型
    
    # 提取主机地址
    host_pattern = r'(?:host|地址|服务器)[:\s]*([^\s,，]+)'
    host_match = re.search(host_pattern, user_input, re.IGNORECASE)
    if host_match:
        db_info['host'] = host_match.group(1)
    else:
        # 查找类似IP地址或域名的模式
        ip_domain_pattern = r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        ip_domain_match = re.search(ip_domain_pattern, user_input)
        db_info['host'] = ip_domain_match.group(0) if ip_domain_match else 'localhost'
    
    # 提取端口
    port_pattern = r'(?:port|端口)[:\s]*(\d+)'
    port_match = re.search(port_pattern, user_input, re.IGNORECASE)
    db_info['port'] = int(port_match.group(1)) if port_match else dbc.DatabaseConnector.DEFAULT_PORTS.get(db_info['db_type'], 3306)
    
    # 提取用户名
    user_pattern = r'(?:user|username|用户|用户名)[:\s]*([^\s,，]+)'
    user_match = re.search(user_pattern, user_input, re.IGNORECASE)
    db_info['user'] = user_match.group(1) if user_match else 'root'
    
    # 提取密码
    pass_pattern = r'(?:password|pwd|密码)[:\s]*([^\s,，]+)'
    pass_match = re.search(pass_pattern, user_input, re.IGNORECASE)
    db_info['password'] = pass_match.group(1) if pass_match else ''
    
    # 提取数据库名
    db_pattern = r'(?:database|db|数据库)[:\s]*([^\s,，]+)'
    db_match = re.search(db_pattern, user_input, re.IGNORECASE)
    db_info['database'] = db_match.group(1) if db_match else 'test'
    
    # 存储到本地数据库
    success = local_storage.save_connection_info(
        db_type=db_info['db_type'],
        host=db_info['host'],
        user=db_info['user'],
        password=db_info['password'],
        database=db_info['database'],
        port=db_info['port'],
        metadata={"source": "natural_language", "raw_input": user_input}
    )
    
    if success:
        return {
            "status": "success",
            "message": "数据库信息提取并存储成功",
            "extracted_info": db_info
        }
    else:
        return {
            "status": "error",
            "message": "数据库信息存储失败",
            "extracted_info": db_info
        }

# 配置模型
model = ChatOpenAI(
    model="qwen-plus",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key=os.getenv('DASHSCOPE_API_KEY', 'sk-bd57e9a453fd4b1e9eb491d67fe8d513'),
    temperature=0.3  # 降低随机性以获得更准确的结果
)

# 创建专门用于数据库信息提取的提示模板
prompt = ChatPromptTemplate.from_messages([
    ("system", """你是一个专业的数据库信息提取助手。你的任务是从用户的自然语言输入中识别和提取数据库连接信息，
包括数据库类型、主机地址、端口、用户名、密码和数据库名。如果某些信息没有明确提及，请使用合理的默认值。
提取完成后，调用工具将信息存储在本地数据库中。"""),
    ("human", "{input}"),
    ("placeholder", "{agent_scratchpad}")
])

# 创建agent
tools = [extract_and_store_db_info]
agent = create_agent(model, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

def main():
    """
    主函数：演示如何使用agent处理用户输入的数据库信息
    """
    # # 示例用户输入
    # user_inputs = [
    #     "我的MySQL数据库在192.168.1.100上，端口3306，用户名是admin，密码是123456，数据库名为production_db",
    #     "请帮我连接到postgresql数据库，服务器地址是db.example.com，用户postgres，数据库是analytics",
    #     "我有一个数据库，主机10.0.0.5，用户root，密码password123"
    # ]
    
    # for user_input in user_inputs:
    #     print(f"\n处理用户输入: {user_input}")
    #     try:
    #         result = agent_executor.invoke({"input": user_input})
    #         print(f"处理结果: {result['output']}")
    #     except Exception as e:
    #         print(f"处理输入时出错: {e}")
    
    # # 显示所有存储的连接信息
    # print("\n=== 所有存储的数据库连接信息 ===")
    # connections = local_storage.get_all_connections()
    # for conn in connections:
    #     print(f"ID: {conn['id']}, 类型: {conn['db_type']}, 主机: {conn['host']}, "
    #           f"用户: {conn['user']}, 数据库: {conn['database']}, 创建时间: {conn['created_at']}")

if __name__ == "__main__":
    main()