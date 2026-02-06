CREATE TABLE `dim_date` (
  `date` date NOT NULL COMMENT '完整日期 (作为主键)',
  `date_short` varchar(10) DEFAULT NULL COMMENT '短日期格式 (YY/MM/DD)',
  `date_medium` varchar(12) DEFAULT NULL COMMENT '中日期格式 (MMM DD, YYYY)',
  `date_long` varchar(20) DEFAULT NULL COMMENT ' 长日期格式 (MMMM DD, YYYY)',
  `date_full` varchar(30) DEFAULT NULL COMMENT ' 完整日期格式 (Weekday, Month DD, YYYY)',
  `day_in_year` int DEFAULT NULL COMMENT ' 一年中的第几天',
  `day_in_month` int DEFAULT NULL COMMENT ' 一月中的第几天',
  `day_name` varchar(10) DEFAULT NULL COMMENT ' 完整的星期几名称 (e.g., Monday)',
  `day_abbreviation` varchar(3) DEFAULT NULL COMMENT ' 星期几缩写 (e.g., Mon)',
  `day_abbreviation_zh` varchar(6) DEFAULT NULL COMMENT ' 星期几缩写 (e.g., 星期一，星期二)',
  `week_in_year` int DEFAULT NULL COMMENT ' 一年中的第几周',
  `week_in_month` int DEFAULT NULL COMMENT ' 一月中的第几周',
  `month_number` int DEFAULT NULL COMMENT ' 月份编号 (1-12)',
  `month_abbreviation` varchar(3) DEFAULT NULL COMMENT ' 月份缩写 (e.g., Jan)',
  `month_abbreviation_zh` varchar(3) DEFAULT NULL COMMENT ' 月份缩写 (e.g., 一月，二月)',
  `year2` varchar(2) DEFAULT NULL COMMENT ' 2位年份 (e.g., 23)',
  `year4` varchar(4) DEFAULT NULL COMMENT ' 4位年份 (e.g., 2023)',
  `quarter_name` varchar(6) DEFAULT NULL COMMENT ' 季度名称 (e.g., Q1)',
  `quarter_name_zh` varchar(6) DEFAULT NULL COMMENT ' 季度名称 (e.g., 第一季度，第二季度)',
  `quarter_number` int DEFAULT NULL COMMENT ' 季度编号 (1-4)',
  `is_first_day_in_week` tinyint(1) DEFAULT NULL COMMENT ' 是否为一周的第一天',
  `is_last_day_in_week` tinyint(1) DEFAULT NULL COMMENT ' 是否为一周的最后一天',
  `is_first_day_in_month` tinyint(1) DEFAULT NULL COMMENT ' 是否为一个月的第一天',
  `is_last_day_in_month` tinyint(1) DEFAULT NULL COMMENT ' 是否为一个月的最后一天',
  `year_quarter` varchar(7) DEFAULT NULL COMMENT ' 年度季度 (e.g., 2023-Q1)',
  `year_month_number` varchar(7) DEFAULT NULL COMMENT ' 年度月份编号 (e.g., 2023-01)',
  `year_month_abbreviation` varchar(8) DEFAULT NULL COMMENT ' 年度月份缩写 (e.g., 2023-Jan)',
  `date_key` int DEFAULT NULL COMMENT ' 日期键 (YYYYMMDD)',
  PRIMARY KEY (`date`)
) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE PROCEDURE `fill_dim_date`(IN start_date DATE, IN end_date DATE)

begin
	
  DECLARE current_date1 DATE;
  DECLARE day_name_zh VARCHAR(6);
  DECLARE month_abbreviation_zh VARCHAR(3);
  DECLARE quarter_name_zh VARCHAR(6);

  SET current_date1 = start_date;

  WHILE current_date1 <= end_date DO

    -- 计算中文星期几
    CASE DAYOFWEEK(current_date1)
      WHEN 1 THEN SET day_name_zh = '星期日';
      WHEN 2 THEN SET day_name_zh = '星期一';
      WHEN 3 THEN SET day_name_zh = '星期二';
      WHEN 4 THEN SET day_name_zh = '星期三';
      WHEN 5 THEN SET day_name_zh = '星期四';
      WHEN 6 THEN SET day_name_zh = '星期五';
      WHEN 7 THEN SET day_name_zh = '星期六';
    END CASE;

    -- 计算中文月份缩写
    CASE MONTH(current_date1)
      WHEN 1 THEN SET month_abbreviation_zh = '一月';
      WHEN 2 THEN SET month_abbreviation_zh = '二月';
      WHEN 3 THEN SET month_abbreviation_zh = '三月';
      WHEN 4 THEN SET month_abbreviation_zh = '四月';
      WHEN 5 THEN SET month_abbreviation_zh = '五月';
      WHEN 6 THEN SET month_abbreviation_zh = '六月';
      WHEN 7 THEN SET month_abbreviation_zh = '七月';
      WHEN 8 THEN SET month_abbreviation_zh = '八月';
      WHEN 9 THEN SET month_abbreviation_zh = '九月';
      WHEN 10 THEN SET month_abbreviation_zh = '十月';
      WHEN 11 THEN SET month_abbreviation_zh = '十一月';
      WHEN 12 THEN SET month_abbreviation_zh = '十二月';
    END CASE;

    -- 计算中文季度名称
    CASE QUARTER(current_date1)
      WHEN 1 THEN SET quarter_name_zh = '第一季度';
      WHEN 2 THEN SET quarter_name_zh = '第二季度';
      WHEN 3 THEN SET quarter_name_zh = '第三季度';
      WHEN 4 THEN SET quarter_name_zh = '第四季度';
    END CASE;

    -- 插入日期数据
    INSERT INTO dim_date (
      `date`, 
      `date_short`, 
      `date_medium`, 
      `date_long`, 
      `date_full`, 
      `day_in_year`, 
      `day_in_month`, 
      `day_name`, 
      `day_abbreviation`, 
      `day_abbreviation_zh`, 
      `week_in_year`, 
      `week_in_month`, 
      `month_number`, 
      `month_abbreviation`, 
      `month_abbreviation_zh`, 
      `year2`, 
      `year4`, 
      `quarter_name`, 
      `quarter_name_zh`, 
      `quarter_number`, 
      `is_first_day_in_week`, 
      `is_last_day_in_week`, 
      `is_first_day_in_month`, 
      `is_last_day_in_month`, 
      `year_quarter`, 
      `year_month_number`, 
      `year_month_abbreviation`, 
      `date_key`
    ) VALUES (
      current_date1, 
      DATE_FORMAT(current_date1, '%y/%m/%d'),  -- 短日期格式
      DATE_FORMAT(current_date1, '%b %d, %Y'), -- 中日期格式
      DATE_FORMAT(current_date1, '%M %d, %Y'), -- 长日期格式
      DATE_FORMAT(current_date1, '%W, %M %d, %Y'), -- 完整日期格式
      DAYOFYEAR(current_date1),  -- 一年中的第几天
      DAY(current_date1),  -- 一月中的第几天
      DAYNAME(current_date1),  -- 完整星期几名称
      LEFT(DAYNAME(current_date1), 3),  -- 星期几缩写
      day_name_zh,  -- 中文星期几缩写
      WEEKOFYEAR(current_date1),  -- 一年中的第几周
      WEEK(current_date1, 5) - WEEK(DATE_SUB(current_date1, INTERVAL DAYOFMONTH(current_date1) - 1 DAY), 5) + 1, -- 一月中的第几周
      MONTH(current_date1),  -- 月份编号
      DATE_FORMAT(current_date1, '%b'), -- 月份缩写
      month_abbreviation_zh, -- 中文月份缩写
      DATE_FORMAT(current_date1, '%y'), -- 2位年份
      DATE_FORMAT(current_date1, '%Y'), -- 4位年份
      CONCAT('Q', QUARTER(current_date1)), -- 季度名称
      quarter_name_zh,  -- 中文季度名称
      QUARTER(current_date1),  -- 季度编号
      IF(DAYOFWEEK(current_date1) = 1, 1, 0), -- 是否为一周的第一天
      IF(DAYOFWEEK(current_date1) = 7, 1, 0), -- 是否为一周的最后一天
      IF(DAY(current_date1) = 1, 1, 0), -- 是否为一个月的第一天
      IF(LAST_DAY(current_date1) = current_date1, 1, 0), -- 是否为一个月的最后一天
      CONCAT(YEAR(current_date1), '-Q', QUARTER(current_date1)), -- 年度季度
      DATE_FORMAT(current_date1, '%Y-%m'), -- 年度月份编号
      DATE_FORMAT(current_date1, '%Y-%b'), -- 年度月份缩写
      DATE_FORMAT(current_date1, '%Y%m%d') -- 日期键
    );

    -- 将日期加1天

    SET current_date1 = DATE_ADD(current_date1, INTERVAL 1 DAY);
  END WHILE;
END

call fill_dim_date('2025-01-01','2025-12-31');