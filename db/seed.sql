##建表部分，用户表，品牌表，汽车表，需求表，评论表，收藏表
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,                             #用户id，自增主键
    username VARCHAR(50) NOT NULL UNIQUE,                             #用户名，唯一索引
    password VARCHAR(100) NOT NULL CHECK (CHAR_LENGTH(password) >= 6), #密码，长度至少为6
    register_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP         #注册时间，默认当前时间
);


CREATE TABLE brand (
    brand_id INT AUTO_INCREMENT PRIMARY KEY,    #品牌id，自增主键
    brand_name VARCHAR(50) NOT NULL,               #品牌名（比如奥迪）
    series_name VARCHAR(50) NOT NULL,                    #车系名(比如德系）
    UNIQUE (brand_name, series_name)      #品牌名+产地必须唯一
);
ALTER TABLE brand
MODIFY COLUMN series_name ENUM('国产','美系','德系','日系') NOT NULL;


CREATE TABLE car (
    car_id INT AUTO_INCREMENT PRIMARY KEY,             #车id，自增主键
    car_name VARCHAR(100) NOT NULL,                     #车名
    brand_id INT NOT NULL,                              #品牌id，外键引用brand表
    energy_type ENUM('燃油', '电动', '混动','增程') NOT NULL,   #能源类型，枚举类型
    annual_cost INT NOT NULL,                           #年成本，单位：元/年
    purpose ENUM('通勤','商务','越野','代步','长途','运输') NOT NULL,
    price INT NOT NULL,                                 #价格
    avg_score DECIMAL(2,1) DEFAULT 3.0,                  #平均评分，保留2位小数

    UNIQUE (brand_id, car_name),    #同品牌不能出现同名车

    FOREIGN KEY (brand_id) REFERENCES brand(brand_id)   #品牌id外键引用brand表
        ON DELETE CASCADE # 品牌删除时，关联的车也删除
);


CREATE TABLE requirement (
    req_id INT AUTO_INCREMENT PRIMARY KEY,                        #需求id，自增主键
    user_id INT NOT NULL,                                       #用户id，外键引用user表
    deposit INT NOT NULL CHECK (deposit >= 0),                  #存款
    monthly_income INT NOT NULL CHECK (monthly_income >= 0),    #月收入，单位：元/月
    monthly_expense INT NOT NULL CHECK (monthly_expense >= 0),  #月支出，单位：元/月
    loan ENUM('是','否') NOT NULL,                              #是否需要贷款，枚举类型
    energy_prefer VARCHAR(50) NOT NULL,                        #能源偏好（比如燃油车）
    brand_prefer VARCHAR(50) NOT NULL,                         #品牌偏好（比如奥迪）
    purpose ENUM('通勤','商务','越野','代步','长途','运输') NOT NULL,      #使用目的
    req_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,    #需求时间，默认当前时间


    FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE CASCADE
);



CREATE TABLE comment (
    comment_id INT AUTO_INCREMENT PRIMARY KEY,        #评论id，自增主键
    car_id INT NOT NULL,                                #车id，外键引用car表
    user_id INT NOT NULL,                               #用户id，外键引用users表
    content TEXT NOT NULL,                              #评论内容
    star INT NOT NULL CHECK (star BETWEEN 1 AND 5),     #评分，1-5分
    comment_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,   #评论时间，默认当前时间


    FOREIGN KEY (car_id) REFERENCES car(car_id)    #车id外键引用car表
        ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id)    #用户id外键引用users表
        ON DELETE CASCADE
);
ALTER TABLE comment
ADD CONSTRAINT uq_user_car UNIQUE (user_id, car_id);    #每个用户只能对一款车进行一次评论，后来的评论会覆盖之前的评论



CREATE TABLE favorite (
    favorite_id INT AUTO_INCREMENT PRIMARY KEY,    #收藏id，自增主键
    user_id INT NOT NULL,                               #用户id，外键引用users表
    car_id INT NOT NULL,                                #车id，外键引用car表
    UNIQUE (user_id, car_id),     -- 联合唯一约束，防止重复收藏
    FOREIGN KEY (user_id) REFERENCES users(user_id)    #用户id外键引用users表
        ON DELETE CASCADE,
    FOREIGN KEY (car_id) REFERENCES car(car_id)    #车id外键引用car表
        ON DELETE CASCADE
);


##索引部分：
CREATE INDEX idx_brand_series ON brand(series_name);  #按照产地搜索品牌
CREATE INDEX idx_car_energy ON car(energy_type);  #按照能源类型搜索车
CREATE INDEX idx_car_brand ON car(brand_id);  #按照品牌输出车型
CREATE INDEX idx_car_avgscore ON car(avg_score);  #输出时要根据平均评分排序
CREATE INDEX idx_car_price ON car(price);   #根据价格筛选车型
CREATE INDEX idx_favorite_user ON favorite(user_id);  #按照用户查看收藏夹

##触发器部分
#1. 评论表插入/更新之后，自动更新车的平均分avg_score
#2.用户删除之后，需求/收藏/评论会自动清理，不需要触发器，因为设置了外键引用的级联删除
#3.汽车被删除之后，评论和收藏也会自动删除，不需要触发器，已经由外键处理
#因此，只需要一类触发器，就是汽车评分的更新  （评论表的更新，插入，删除）
#还需要注意的是MySQL开启了二进制日志，创建触发器、存储过程，函数时，mysql要求有super权限，否则为了安全不允许创建
    #需要-- 登录 root
    #SET GLOBAL log_bin_trust_function_creators = 1;注意，重启之后会恢复默认

 #新评论
DELIMITER $$
CREATE TRIGGER trg_comment_after_insert
AFTER INSERT ON comment   #触发时机为添加新评论
FOR EACH ROW
BEGIN
    -- 重新计算该车的平均评分
    UPDATE car
    SET avg_score = (
        SELECT IFNULL(AVG(star), 0)
        FROM comment
        WHERE car_id = NEW.car_id
    )
    WHERE car_id = NEW.car_id;
END $$
DELIMITER ;


#修改评论
DELIMITER $$
CREATE TRIGGER trg_comment_after_update
AFTER UPDATE ON comment
FOR EACH ROW
BEGIN
    IF NEW.star <> OLD.star THEN
        UPDATE car
        SET avg_score = (
            SELECT IFNULL(AVG(star), 0)
            FROM comment
            WHERE car_id = NEW.car_id
        )
        WHERE car_id = NEW.car_id;
    END IF;
END $$
DELIMITER ;


#删除评论
DELIMITER $$
CREATE TRIGGER trg_comment_after_delete
AFTER DELETE ON comment
FOR EACH ROW
BEGIN
    UPDATE car
    SET avg_score = (
        SELECT IFNULL(AVG(star), 0)
        FROM comment
        WHERE car_id = OLD.car_id
    )
    WHERE car_id = OLD.car_id;
END $$
DELIMITER ;

#视图部分
#为每个系列生成视图，方便搜索品牌，以提高查询效率
-- 国产品牌视图
CREATE VIEW view_brand_chinese AS
SELECT brand_id, brand_name
FROM brand
WHERE series_name = '国产';

-- 美系品牌视图
CREATE VIEW view_brand_american AS
SELECT brand_id, brand_name
FROM brand
WHERE series_name = '美系';

-- 德系品牌视图
CREATE VIEW view_brand_german AS
SELECT brand_id, brand_name
FROM brand
WHERE series_name = '德系';

-- 日系品牌视图
CREATE VIEW view_brand_japanese AS
SELECT brand_id, brand_name
FROM brand
WHERE series_name = '日系';


#查询入口
SHOW TABLES;  #所有的视图和表

#所有的索引
SHOW INDEX FROM brand;
SHOW INDEX FROM car;
SHOW INDEX FROM favorite;

SHOW TRIGGERS; #所有的触发器











