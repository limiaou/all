CREATE TABLE dim_date (
  date date NOT NULL ,
  date_short varchar(10) DEFAULT NULL,
  date_medium varchar(12) DEFAULT NULL,
  date_long varchar(20) DEFAULT NULL,
  date_full varchar(30) DEFAULT NULL ,
  day_in_year int DEFAULT NULL  ,
  day_in_month int DEFAULT NULL  ,
  day_name varchar(10) DEFAULT NULL ,
  day_abbreviation varchar(3) DEFAULT NULL ,
  day_abbreviation_zh varchar(6) DEFAULT NULL,
  week_in_year int DEFAULT NULL  ,
  week_in_month int DEFAULT NULL  ,
  month_number int DEFAULT NULL  ,
  month_abbreviation varchar(3) DEFAULT NULL ,
  month_abbreviation_zh varchar(3) DEFAULT NULL,
  year2 varchar(3) DEFAULT NULL ,
  year4 varchar(4) DEFAULT NULL ,
  quarter_name varchar(6) DEFAULT NULL ,
  quarter_name_zh varchar(6) DEFAULT NULL ,
  quarter_number int DEFAULT NULL ,
  is_first_day_in_week smallint DEFAULT NULL,
  is_last_day_in_week smallint DEFAULT NULL ,
  is_first_day_in_month smallint DEFAULT NULL ,
  is_last_day_in_month smallint DEFAULT NULL  ,
  year_quarter varchar(7) DEFAULT NULL ,
  year_month_number varchar(7) DEFAULT NULL,
  year_month_abbreviation varchar(8) DEFAULT NULL ,
  date_key int DEFAULT NULL,
  PRIMARY KEY (date)
);

COMMENT  ON COLUMN dim_date.date   is '完整日期 (作为主键)';
COMMENT  ON COLUMN dim_date.date_short    is '短日期格式 (YY/MM/DD)';
COMMENT  ON COLUMN dim_date.date_medium    is '中日期格式 (MMM DD; YYYY)';
COMMENT  ON COLUMN dim_date.date_long    is ' 长日期格式 (MMMM DD; YYYY)';
COMMENT  ON COLUMN dim_date.date_full    is ' 完整日期格式 (Weekday; Month DD; YYYY)';
COMMENT  ON COLUMN dim_date.day_in_year    is ' 一年中的第几天';
COMMENT  ON COLUMN dim_date.day_in_month    is ' 一月中的第几天';
COMMENT  ON COLUMN dim_date.day_name    is ' 完整的星期几名称 (e.g.; Monday)';
COMMENT  ON COLUMN dim_date.day_abbreviation   is ' 星期几缩写 (e.g.; Mon)';
COMMENT  ON COLUMN dim_date.day_abbreviation_zh   is ' 星期几缩写 (e.g.; 星期一，星期二)';
COMMENT  ON COLUMN dim_date.week_in_year    is ' 一年中的第几周';
COMMENT  ON COLUMN dim_date.week_in_month    is ' 一月中的第几周';
COMMENT  ON COLUMN dim_date.month_number    is ' 月份编号 (1-12)';
COMMENT  ON COLUMN dim_date.month_abbreviation   is ' 月份缩写 (e.g.; Jan)';
COMMENT  ON COLUMN dim_date.month_abbreviation_zh   is ' 月份缩写 (e.g.; 一月，二月)';
COMMENT  ON COLUMN dim_date.year2   is ' 2位年份 (e.g.; 23)';
COMMENT  ON COLUMN dim_date.year4   is ' 4位年份 (e.g.; 2023)';
COMMENT  ON COLUMN dim_date.quarter_name   is ' 季度名称 (e.g.; Q1)';
COMMENT  ON COLUMN dim_date.quarter_name_zh   is ' 季度名称 (e.g.; 第一季度，第二季度)';
COMMENT  ON COLUMN dim_date.quarter_number    is ' 季度编号 (1-4)';
COMMENT  ON COLUMN dim_date.is_first_day_in_week    is ' 是否为一周的第一天';
COMMENT  ON COLUMN dim_date.is_last_day_in_week    is ' 是否为一周的最后一天';
COMMENT  ON COLUMN dim_date.is_first_day_in_month    is ' 是否为一个月的第一天';
COMMENT  ON COLUMN dim_date.is_last_day_in_month    is ' 是否为一个月的最后一天';
COMMENT  ON COLUMN dim_date.year_quarter   is ' 年度季度 (e.g.; 2023-Q1)';
COMMENT  ON COLUMN dim_date.year_month_number   is ' 年度月份编号 (e.g.; 2023-01)';
COMMENT  ON COLUMN dim_date.year_month_abbreviation   is ' 年度月份缩写 (e.g.; 2023-Jan)';
COMMENT  ON COLUMN dim_date.date_key    is ' 日期键 (YYYYMMDD)';

CREATE OR REPLACE FUNCTION fill_dim_date(start_date DATE, end_date DATE)
RETURNS VOID AS $$
INSERT INTO dim_date (
    date,
    date_short,
    date_medium,
    date_long,
    date_full,
    day_in_year,
    day_in_month,
    day_name,
    day_abbreviation,
    day_abbreviation_zh,
    week_in_year,
    week_in_month,
    month_number,
    month_abbreviation,
    month_abbreviation_zh,
    year2,
    year4,
    quarter_name,
    quarter_name_zh,
    quarter_number,
    is_first_day_in_week,
    is_last_day_in_week,
    is_first_day_in_month,
    is_last_day_in_month,
    year_quarter,
    year_month_number,
    year_month_abbreviation,
    date_key
)
SELECT
    generated_date AS date, -- 日期
    TO_CHAR(generated_date, 'YY/MM/DD') AS date_short, -- 短日期格式
    TO_CHAR(generated_date, 'Mon DD, YYYY') AS date_medium, -- 中日期格式
    TO_CHAR(generated_date, 'Month DD, YYYY') AS date_long, -- 长日期格式
    TO_CHAR(generated_date, 'Day, Month DD, YYYY') AS date_full, -- 完整日期格式
    EXTRACT(DOY FROM generated_date) AS day_in_year, -- 一年中的第几天
    EXTRACT(DAY FROM generated_date) AS day_in_month, -- 一月中的第几天
    TO_CHAR(generated_date, 'Day') AS day_name, -- 完整星期几名称 (英文)
    UPPER(SUBSTRING(TO_CHAR(generated_date, 'Day') FROM 1 FOR 3)) AS day_abbreviation, -- 星期几缩写 (英文)
    (CASE EXTRACT(ISODOW FROM generated_date) -- 中文星期几
        WHEN 1 THEN '星期一'
        WHEN 2 THEN '星期二'
        WHEN 3 THEN '星期三'
        WHEN 4 THEN '星期四'
        WHEN 5 THEN '星期五'
        WHEN 6 THEN '星期六'
        WHEN 7 THEN '星期日'
    END) AS day_abbreviation_zh,
    EXTRACT(WEEK FROM generated_date) AS week_in_year, -- 一年中的第几周 (ISO周)
    EXTRACT(WEEK FROM generated_date) - EXTRACT(WEEK FROM (DATE_TRUNC('month', generated_date))) + 1 AS week_in_month, -- 一月中的第几周
    EXTRACT(MONTH FROM generated_date) AS month_number, -- 月份编号
    TO_CHAR(generated_date, 'Mon') AS month_abbreviation, -- 月份缩写 (英文)
    (CASE EXTRACT(MONTH FROM generated_date) -- 中文月份
        WHEN 1 THEN '一月'
        WHEN 2 THEN '二月'
        WHEN 3 THEN '三月'
        WHEN 4 THEN '四月'
        WHEN 5 THEN '五月'
        WHEN 6 THEN '六月'
        WHEN 7 THEN '七月'
        WHEN 8 THEN '八月'
        WHEN 9 THEN '九月'
        WHEN 10 THEN '十月'
        WHEN 11 THEN '十一月'
        WHEN 12 THEN '十二月'
    END) AS month_abbreviation_zh,
    EXTRACT(YEAR FROM generated_date)::TEXT AS year4, -- 4位年份
    SUBSTRING(EXTRACT(YEAR FROM generated_date)::TEXT FROM 3 FOR 2) AS year2, -- 2位年份
    'Q' || EXTRACT(QUARTER FROM generated_date) AS quarter_name, -- 季度名称 (英文)
    (CASE EXTRACT(QUARTER FROM generated_date) -- 中文季度名称
        WHEN 1 THEN '第一季度'
        WHEN 2 THEN '第二季度'
        WHEN 3 THEN '第三季度'
        WHEN 4 THEN '第四季度'
    END) AS quarter_name_zh,
    EXTRACT(QUARTER FROM generated_date) AS quarter_number, -- 季度编号
    (CASE WHEN EXTRACT(ISODOW FROM generated_date) = 1 THEN 1 ELSE 0 END) AS is_first_day_in_week, -- 是否为一周的第一天 (周一)
    (CASE WHEN EXTRACT(ISODOW FROM generated_date) = 7 THEN 1 ELSE 0 END) AS is_last_day_in_week, -- 是否为一周的最后一天 (周日)
    (CASE WHEN EXTRACT(DAY FROM generated_date) = 1 THEN 1 ELSE 0 END) AS is_first_day_in_month, -- 是否为一个月的第一天
    (CASE WHEN generated_date = (DATE_TRUNC('MONTH', generated_date) + INTERVAL '1 MONTH - 1 day')::DATE THEN 1 ELSE 0 END) AS is_last_day_in_month, -- 是否为一个月的最后一天
    EXTRACT(YEAR FROM generated_date) || '-Q' || EXTRACT(QUARTER FROM generated_date) AS year_quarter, -- 年度季度
    TO_CHAR(generated_date, 'YYYY-MM') AS year_month_number, -- 年度月份编号
    TO_CHAR(generated_date, 'YYYY-Mon') AS year_month_abbreviation, -- 年度月份缩写
    EXTRACT(YEAR FROM generated_date)::INT * 10000 + 
EXTRACT(MONTH FROM generated_date)::INT * 100 + 
EXTRACT(DAY FROM generated_date)::INT AS date_key -- 日期键
FROM
    generate_series(start_date, end_date, INTERVAL '1 day') AS generated_date; -- 利用generate_series生成日期序列[3,5](@ref)
$$ LANGUAGE SQL;

ALTER TABLE dim_date ALTER COLUMN year2 TYPE VARCHAR(4);
-- 清空目标表（如果需要）
TRUNCATE TABLE dim_date;

-- 调用函数填充数据，例如填充2025年的数据
SELECT fill_dim_date(DATE '2025-01-01', DATE '2025-12-31');