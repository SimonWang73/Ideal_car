# services.py
from db import db, User, Brand, Car, Comment, Favorite
from sqlalchemy import or_, func

# ---------- 用户注册/登录 ----------
def register_user(username: str, password: str) -> bool:    #：str和-->bool是类型注解，不是语法要求
    if db.session.query(User).filter_by(username=username).first():
        return False   #检查用户名是否存在，如果已经存在，则注册不成功，返回False
    user = User(username=username, password=password)  #创建新用户对象
    db.session.add(user)  #将新用户对象添加到数据库会话中
    db.session.commit()  #提交，将数据保存至数据库
    return True

def login_user(username: str, password: str):
    user = db.session.query(User).filter_by(username=username).first()
    if user and user.password == password:
        return user
    return None

# ---------- 收藏 ----------
def add_favorite(user_id: int, car_id: int) -> bool:   #添加收藏
    if db.session.query(Favorite).filter_by(user_id=user_id, car_id=car_id).first():
        return False    #如果该收藏已经存在，则添加失败
    fav = Favorite(user_id=user_id, car_id=car_id)  #新建收藏记录，并添加到数据库
    db.session.add(fav)
    db.session.commit()
    return True

def remove_favorite(user_id: int, car_id: int) -> bool:
    fav = db.session.query(Favorite).filter_by(user_id=user_id, car_id=car_id).first()
    if not fav:  #如果该收藏本身就不存在，则删除失败
        return False
    db.session.delete(fav)
    db.session.commit()
    return True

#返回以收藏记录为核心，能直接关联到对应车辆/品牌数据的结果，不用再单独查询汽车和品牌表
def list_favorites(user_id: int):
    return db.session.query(Favorite).join(Car).join(Brand).filter(Favorite.user_id==user_id).all()

# ---------- 评论 ----------
def add_or_update_comment(user_id: int, car_id: int, content: str, star: int):
    comment = db.session.query(Comment).filter_by(user_id=user_id, car_id=car_id).first()
    #如果用户已经对车辆发表过评论，则更新评论内容和评分，如果未发过，则新增一条评论
    if comment:
        comment.content = content
        comment.star = star
    else:
        comment = Comment(user_id=user_id, car_id=car_id, content=content, star=star)
        db.session.add(comment)
    db.session.commit()
    return True

# ---------- 条件选车 ----------
def calculate_affordability(deposit, monthly_income, monthly_expense):
    #首先计算每个月能拿多少钱还贷，值为收入减去支出的30%
    available_monthly_payment = (monthly_income - monthly_expense) * 0.3
    if available_monthly_payment <= 0: #如果入不敷出，就全款购买
        return float(deposit)
    max_loan_term = 60  #最长贷款期限为5年
    monthly_interest_rate = 0.05/12 #月利率
    if monthly_interest_rate > 0: #等额本息公式计算可贷款总额
        loan_amount = available_monthly_payment * ((1 - (1 + monthly_interest_rate) ** -max_loan_term)/monthly_interest_rate)
    else:
        loan_amount = available_monthly_payment*max_loan_term
    return deposit + loan_amount  #返回最终预算

def recommend_cars(deposit, monthly_income, monthly_expense,
                   loan=None, purpose=None, energy=None, brand_pref=None):
#先使用上一个函数来计算用户的最高预算
    max_price = calculate_affordability(deposit, monthly_income, monthly_expense)

    results = []  #存储最终推荐的车辆列表

    # ---------- 1. 严格匹配：价格下限 ≥ deposit，价格上限 1.1*max_price ----------
#依次：价格、用途、能源、品牌筛选
    q1 = db.session.query(Car).join(Brand).filter(Car.price >= deposit, Car.price <= max_price*1.1)
    if purpose: q1 = q1.filter(Car.purpose==purpose)
    if energy: q1 = q1.filter(Car.energy_type==energy)
    if brand_pref: q1 = q1.filter(Brand.brand_name==brand_pref)
#两个排序规则，先按照评分，在评分相同的情况下看相同两者分别和预算的差距，差距小的在前
    results.extend(q1.order_by(Car.avg_score.desc(), func.abs(Car.price - max_price)).limit(10).all())
    if len(results) >= 5:  #如果能够凑够5辆，则直接返回前10辆
        return results[:10]

    # ---------- 2. 放宽品牌 ----------
#首次放宽条件，先将预算增加到1.2倍，然后去掉品牌限制，后续放宽类似
    q2 = db.session.query(Car).join(Brand).filter(Car.price >= deposit, Car.price <= max_price*1.2)
    if purpose: q2 = q2.filter(Car.purpose==purpose)
    if energy: q2 = q2.filter(Car.energy_type==energy)
    # 不再限制 brand_pref
    results.extend([c for c in q2.order_by(Car.avg_score.desc(), func.abs(Car.price - max_price)).limit(10).all()
                    if c not in results])
    if len(results) >= 5:
        return results[:10]

    # ---------- 3. 放宽能源 ----------
    q3 = db.session.query(Car).join(Brand).filter(Car.price >= deposit, Car.price <= max_price*1.3)
    if purpose: q3 = q3.filter(Car.purpose==purpose)
    results.extend([c for c in q3.order_by(Car.avg_score.desc(), func.abs(Car.price - max_price)).limit(10).all()
                    if c not in results])
    if len(results) >= 5:
        return results[:10]

    # ---------- 4. 只限制价格 ----------
    q4 = db.session.query(Car).filter(Car.price >= deposit, Car.price <= max_price*1.4)
    results.extend([c for c in q4.order_by(Car.avg_score.desc(), func.abs(Car.price - max_price)).limit(10).all()
                    if c not in results])

    return results[:10]


#需求库同步
from datetime import datetime
from db import Requirement

def save_requirement(user_id, deposit, monthly_income, monthly_expense,
                     loan=None, purpose=None, energy=None, brand_pref=None):
    """
    保存用户的选车需求到 Requirement 表
    """
    if user_id is None:
        return False  # 游客不保存，不会中断或抛出异常

    req = Requirement(
        user_id=user_id,
        deposit=deposit,
        monthly_income=monthly_income,
        monthly_expense=monthly_expense,
        loan=loan if loan else '否',
        purpose=purpose if purpose else '通勤',
        energy_prefer=energy if energy else '不限',  #能源和品牌是非空约束，可以选择不限
        brand_prefer=brand_pref if brand_pref else '不限',
        req_time=datetime.now()
    )
    db.session.add(req)
    db.session.commit()
    return True


# ---------- 查询 ----------
def get_brands_by_series(series_name):
    return db.session.query(Brand).filter_by(series_name=series_name).all()

def get_cars_by_brand(brand_name):
    return db.session.query(Car).join(Brand).filter(Brand.brand_name==brand_name).all()

def get_top_cars_by_energy(energy_type, limit=10):
    return db.session.query(Car).filter(Car.energy_type==energy_type).order_by(Car.avg_score.desc()).limit(limit).all()

def get_car_details(car_id):
    return db.session.query(Car).join(Brand).filter(Car.car_id==car_id).first()
