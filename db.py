# db.py
from flask_sqlalchemy import SQLAlchemy
from flask import Flask
"""
flask这里没有起到Web服务器的作用，而是作为一个应用上下文管理器和依赖注入容器
1. 提供应用上下文
with app.app_context():  # ⬅️ 关键作用：创建应用上下文
    db.create_all()
    # 其他数据库操作...
    SQLAlchemy需要知道它在哪个Flask应用中工作，数据库连接、配置信息等都存储在应用上下文中，没有上下文，db.create_all()和db.session无法工作
2. 配置管理    
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///test.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  
Flask作为配置的载体，统一管理数据库连接信息
3. 依赖注入容器
db = SQLAlchemy(app)  # ⬅️ 将app注入给SQLAlchemy0
SQLAlchemy实例需要绑定到具体的Flask应用，通过app，SQLAlchemy能获取配置，注册关闭钩子等
"""
app = Flask(__name__)
# 使用你的数据库配置，括号里的的配置键名不区分大小写
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://car_admin:@127.0.0.1:3306/ideal_car'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False   #关闭修改对象追踪，节省资源

db = SQLAlchemy(app)  #初始化SQLAlchemy实例db，后续所  有模型都通过它定义


#如果表已经存在，SQLALchemy不会重复创建表，定义模型的目的是用python对象操作数据库，支持ORM语法和查询
# ---------- 模型定义 ----------
class User(db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    register_time = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())

class Brand(db.Model):
    __tablename__ = 'brand'
    brand_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    brand_name = db.Column(db.String(50), nullable=False)
    series_name = db.Column(db.Enum('国产','美系','德系','日系'), nullable=False)
    __table_args__ = (db.UniqueConstraint('brand_name','series_name', name='uq_brand_series'),)

class Car(db.Model):
    __tablename__ = 'car'
    car_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    car_name = db.Column(db.String(100), nullable=False)
    brand_id = db.Column(db.Integer, db.ForeignKey('brand.brand_id', ondelete='CASCADE'), nullable=False)
    energy_type = db.Column(db.Enum('燃油', '电动', '混动','增程'), nullable=False)
    annual_cost = db.Column(db.Integer, nullable=False)
    purpose = db.Column(db.Enum('通勤','商务','越野','代步','长途','运输'), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    avg_score = db.Column(db.DECIMAL(2,1), default=3.0)
    __table_args__ = (db.UniqueConstraint('brand_id','car_name', name='uq_brand_car'),)
    brand = db.relationship('Brand', backref=db.backref('cars', lazy=True))

class Requirement(db.Model):
    __tablename__ = 'requirement'
    req_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    deposit = db.Column(db.Integer, nullable=False)
    monthly_income = db.Column(db.Integer, nullable=False)
    monthly_expense = db.Column(db.Integer, nullable=False)
    loan = db.Column(db.Enum('是','否'), nullable=False)
    energy_prefer = db.Column(db.String(50), nullable=False)
    brand_prefer = db.Column(db.String(50), nullable=False)
    purpose = db.Column(db.Enum('通勤','商务','越野','代步','长途','运输'), nullable=False)
    req_time = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())
    user = db.relationship('User', backref=db.backref('requirements', lazy=True))

class Comment(db.Model):
    __tablename__ = 'comment'
    comment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    car_id = db.Column(db.Integer, db.ForeignKey('car.car_id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    star = db.Column(db.Integer, nullable=False)
    comment_time = db.Column(db.TIMESTAMP, server_default=db.func.current_timestamp())
    __table_args__ = (db.UniqueConstraint('user_id','car_id', name='uq_user_car'),)
    user = db.relationship('User', backref=db.backref('comments', lazy=True))
    car = db.relationship('Car', backref=db.backref('comments', lazy=True))

class Favorite(db.Model):
    __tablename__ = 'favorite'
    favorite_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    car_id = db.Column(db.Integer, db.ForeignKey('car.car_id', ondelete='CASCADE'), nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id','car_id', name='uq_user_favorite'),)
    user = db.relationship('User', backref=db.backref('favorites', lazy=True))
    car = db.relationship('Car', backref=db.backref('favorites', lazy=True))
