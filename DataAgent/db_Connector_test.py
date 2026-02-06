import db_Connector as dbc
import logging
def test_connection(self) -> Dict[str, Any]:
        """
        测试数据库连接并返回基本信息
        """
        try:
            if not self.pool and not self.client:
                self.connect()
            
            # 获取数据库版本信息
            version_queries = {
                'postgresql': "SELECT version()",
                'mysql': "SELECT version()", 
                'clickhouse': "SELECT version()",
                'sqlserver': "SELECT @@VERSION"
            }
            
            version_query = version_queries.get(self.db_type)
            version_result = self.execute_query(version_query) if version_query else None
            
            return {
                'status': 'success',
                'db_type': self.DB_TYPES[self.db_type],
                'version': version_result[0][0] if version_result else '未知',
                'database': self.database,
                'host': self.host,
                'port': self.port
            }
            
        except Exception as e:
            return {'status': 'failed', 'error': str(e)}
    
def example_usage():
    """使用示例"""
    
    # PostgreSQL 连接示例
    pg_connector = dbc.DatabaseConnector(
        db_type='postgresql',
        host='localhost',
        user='superset_user',
        password='admin',
        database='postgres',
        port=5432
    )
    
    # 测试连接
    pg_test = pg_connector.test_connection()
    print(f"PostgreSQL 连接测试: {pg_test}")
    
    # 执行查询
    results = pg_connector.execute_query("SELECT * FROM dim_date LIMIT 5")
    print(f"查询结果: {results}")
    
    # MySQL 连接示例
    mysql_connector = dbc.DatabaseConnector(
        db_type='mysql',
        host='localhost',
        user='root',
        password='admin',
        database='test',
        port=3306
    )
    
    # 使用上下文管理器（推荐）
    with mysql_connector as db:
        table_info = db.get_table_info('dim_date')
        print(f"表结构信息: {table_info}")
    
    # 自动关闭连接


if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO)
    example_usage()