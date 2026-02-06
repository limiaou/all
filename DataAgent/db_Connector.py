import psycopg2
import pymysql
import pyodbc
from typing import Dict, Any, Optional
from dbutils.pooled_db import PooledDB
import logging
import clickhouse_connect

class DatabaseConnector:
    """
    通用数据库连接工具类，支持 PostgreSQL 和 MySQL
    """
    
    # 数据库类型映射
    DB_TYPES = {
        'postgresql': 'PostgreSQL',
        'mysql': 'MySQL',
        'clickhouse': 'ClickHouse'
    }
    
    # 默认端口映射
    DEFAULT_PORTS = {
        'postgresql': 5432,
        'mysql': 3306,
        'clickhouse': 8123,
        'sqlserver': 1433
    }
    
    def __init__(self, db_type: str, host: str, user: str, password: str, 
                 database: str, port: Optional[int] = None, **kwargs):
        """
        初始化数据库连接参数
        
        Args:
            db_type: 数据库类型 ('postgresql' 或 'mysql')
            host: 数据库主机地址
            user: 用户名
            password: 密码
            database: 数据库名称
            port: 端口号，如未提供则使用默认端口
            **kwargs: 其他数据库特定参数
        """
        self.db_type = db_type.lower()
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.port = port or self.DEFAULT_PORTS.get(self.db_type)
        self.connection_params = kwargs
        self.connection = None
        self.pool = None
        self.client = None

        # 验证数据库类型
        if self.db_type not in self.DB_TYPES:
            raise ValueError(f"不支持的数据库类型: {db_type}。支持的类型: {list(self.DB_TYPES.keys())}")
    
    def connect(self) -> bool:
        """
        建立数据库连接
        
        Returns:
            bool: 连接是否成功
        """
        try:
            if self.db_type == 'clickhouse':
                # 使用clickhouse-connect建立连接[1,2](@ref)
                self.client = clickhouse_connect.get_client(
                    host=self.host,
                    port=self.port,
                    user=self.user,
                    password=self.password,
                    database=self.database,
                    **self.connection_params
                )
                logging.info("成功连接到ClickHouse数据库")
            else:
                # 为SQL数据库创建连接池[8](@ref)
                creator = self._get_connection_creator()
                
                self.pool = PooledDB(
                    creator=creator,
                    mincached=2,
                    maxcached=5,
                    maxconnections=20,
                    blocking=True,
                    host=self.host,
                    port=self.port,
                    user=self.user,
                    password=self.password,
                    database=self.database,
                    **self.connection_params
                )
                logging.info(f"成功创建{self.DB_TYPES[self.db_type]}数据库连接池")
            
            
        except Exception as e:
            logging.error(f"数据库连接失败: {e}")
            return False
    
    def _get_connection_creator(self):
        """获取对应数据库的连接创建器"""
        creators = {
            'postgresql': psycopg2,
            'mysql': pymysql,
            'sqlserver': pyodbc
        }
        return creators.get(self.db_type)
    
    def execute_query(self, query: str, params: Optional[tuple] = None, 
                     return_dataframe: bool = False) -> Union[List[tuple], pd.DataFrame, None]:
        """
        执行SQL查询并返回结果
        
        Args:
            query: SQL查询语句
            params: 查询参数
            return_dataframe: 是否返回Pandas DataFrame
            
        Returns:
            查询结果列表或DataFrame
        """
        try:
            if self.db_type == 'clickhouse':
                # ClickHouse查询执行[1,2](@ref)
                if return_dataframe:
                    result = self.client.query_df(query, parameters=params)
                else:
                    result = self.client.query(query, parameters=params)
                    if result and hasattr(result, 'result_rows'):
                        result = result.result_rows
                return result
            else:
                # 传统SQL数据库查询执行
                conn = self.pool.connection()
                try:
                    with conn.cursor() as cursor:
                        cursor.execute(query, params)
                        
                        if query.strip().lower().startswith(('select', 'show', 'describe')):
                            result = cursor.fetchall()
                            if return_dataframe:
                                # 将结果转换为DataFrame
                                columns = [desc[0] for desc in cursor.description]
                                result = pd.DataFrame(result, columns=columns)
                            return result
                        else:
                            conn.commit()
                            return None
                finally:
                    conn.close()
                    
        except Exception as e:
            logging.error(f"查询执行失败: {e}")
            if self.db_type != 'clickhouse' and 'conn' in locals():
                conn.rollback()
            return None
    
    def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """
        获取表结构信息（根据数据库类型使用不同的查询）[2](@ref)
        """
        queries = {
            'postgresql': """
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_name = %s
                ORDER BY ordinal_position
            """,
            'mysql': """
                SELECT column_name, data_type, is_nullable, column_default
                FROM information_schema.columns 
                WHERE table_name = %s AND table_schema = DATABASE()
                ORDER BY ordinal_position
            """,
            'clickhouse': """
                SELECT name, type, default_expression, comment
                FROM system.columns 
                WHERE table = %(table_name)s AND database = %(database)s
                ORDER BY position
            """,
            'sqlserver': """
                SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_NAME = ?
                ORDER BY ORDINAL_POSITION
            """
        }
        
        query = queries.get(self.db_type)
        if not query:
            return {'error': f"不支持的数据库类型: {self.db_type}"}
        
        params = (table_name,) if self.db_type != 'clickhouse' else {
            'table_name': table_name, 'database': self.database
        }
        
        results = self.execute_query(query, params)
        return {
            'table_name': table_name,
            'database': self.database,
            'columns': results or []
        }
    
    
    def close(self):
        """关闭数据库连接"""
        try:
            if self.client:
                self.client.close()
            if self.pool:
                self.pool.close()
            logging.info("数据库连接已关闭")
        except Exception as e:
            logging.error(f"关闭连接时出错: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出"""
        self.close()

    def __del__(self):
        """析构函数"""
        self.close()

