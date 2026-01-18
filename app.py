# app.py
from services import *  #导入业务层函数
from db import db, app  #导入数据库实例db和Flask应用实例app

#首先定义一个函数，安全获取整数输入
def input_int(prompt, minv=0, maxv=3000000): #默认大于0，小于三百万
    while True:
        try:
            v = int(input(prompt).strip())
            if (minv is not None and v < minv) or (maxv is not None and v > maxv):
                print(f"请输入范围 [{minv}, {maxv}] 的整数")
                continue
            return v
        except:
            print("请输入整数")


#系统的第一个入口，处理【登录/注册/游客进入/退出】逻辑
#这里最终返回值赋值给session，就是用户身份凭证，没有这个session字典，函数就无法判断当前用户是谁，是否有操作权限
def show_login_menu():
    print("=== 欢迎使用汽车推荐系统（终端版） ===")
    while True:
        print("1) 登录\n2) 注册\n3) 游客进入\n0) 退出")
        c = input("选择: ").strip()
        if c=="1":
            u=input("用户名: "); p=input("密码: ")
            user=login_user(u,p)
            if user: return {'user_id':user.user_id,'username':user.username,'is_guest':False}
            else: print("用户名或密码错误")
        elif c=="2":
            u=input("用户名: "); p=input("密码>=6: ")
            if len(p)<6: print("密码太短"); continue
            if register_user(u,p): print("注册成功")
            else: print("注册失败")
        elif c=="3":
            print("游客进入")
            return {'user_id':None,'username':'guest','is_guest':True} #is_guest用于判断后续判断是否能够评论和收藏
        elif c=="0": exit(0)

#分发用户选择的功能，调用对应的处理函数，依赖session字典
def main_menu(session):
    while True:
        print("\n1) 条件选车\n2) 搜索看车\n3) 精准评论\n4) 查看收藏\n9) 登出\n0) 退出")
        c=input("选择: ").strip()
        if c=="1": handle_recommend(session)
        elif c=="2": handle_search(session)
        elif c=="3": handle_comment(session)
        elif c=="4": handle_favorites(session)
        elif c=="9": return
        elif c=="0": exit(0)

def handle_recommend(session):
    print("--- 条件选车 ---")
    #首先收集用户的财务条件和偏好
    deposit=input_int("存款: "); income=input_int("月收入: "); expense=input_int("月支出: ")
    purpose=input("使用目的(通勤/商务/越野/代步/长途/运输)（可空）: ").strip() or None
    loan=input("是否贷款(是/否)可空: ").strip() or None
    energy=input("能源偏好(燃油/电动/混动/增程)（可空）: ").strip() or None
    brand=input("品牌偏好（可空）: ").strip() or None
    #然后调用业务层推荐函数，生成推荐车辆列表
    cars=recommend_cars(deposit,income,expense,None,purpose,energy,brand)
    if not session['is_guest']:  #非游客用户会保存选车需求到数据库
        save_requirement(
            user_id=session['user_id'],
            deposit=deposit,
            monthly_income=income,
            monthly_expense=expense,
            loan=loan,
            purpose=purpose,
            energy=energy,
            brand_pref=brand
        )

    if not cars: print("无推荐"); return
    for i,c in enumerate(cars,1): #遍历cars列表，i从1开始计数而不是0
        print(f"{i}) [{c.car_id}] {c.brand.brand_name} {c.car_name} 价格:{c.price} 评分:{c.avg_score}")
    sel=input_int("输入序号查看详情0返回: ",0,len(cars))  #调用整数验证函数，指定输入范围是从0到cars列表长度
    if sel==0: return
    show_car_and_actions(session,cars[sel-1].car_id) #调用下一个查看详情函数

def show_car_and_actions(session, car_id):
    c=get_car_details(car_id)
    if not c: print("车型不存在"); return
    for attr in ['car_id','car_name','brand_id','brand_name','series_name','energy_type','price','purpose','annual_cost','avg_score']:
        #首先检查是否有这个值，然后打印该属性和该属性值（这些hasattr等都是python的内置函数）
        if hasattr(c,attr): print(f"{attr}: {getattr(c,attr)}")
    if not session['is_guest']:  #不是游客才能收藏或评论
        print("1) 收藏 2) 取消收藏 3) 查看评论 0) 返回")
        choice = input("选择: ").strip()
        if choice == "1":
            print("收藏成功" if add_favorite(session['user_id'], car_id) else "已收藏")
        elif choice == "2":
            print("取消成功" if remove_favorite(session['user_id'], car_id) else "未收藏")
        elif choice == "3":
            comments = db.session.query(Comment).join(User).filter(Comment.car_id == car_id).order_by(
                Comment.comment_time.desc()).all()
            if not comments:
                print("暂无评论")
            else:
                for c in comments:
                    print(f"[{c.comment_time}] {c.user.username} 评分:{c.star} 内容:{c.content}")

def handle_search(session):
    print("1) 产地/系列 2) 品牌 3) 能源 0) 返回"); c=input("选择: ").strip()
    if c=="1":
        s=input("系列(国产/美系/德系/日系): ")
        brands=get_brands_by_series(s)
        for b in brands: print(f"[{b.brand_id}] {b.brand_name}")
    elif c=="2":
        b=input("品牌名: "); cars=get_cars_by_brand(b)
        for c in cars: print(f"[{c.car_id}] {c.brand.brand_name} {c.car_name} 价格:{c.price} 评分:{c.avg_score}")
        sel=input_int("输入 car_id 查看详情0返回: ",0)
        if sel!=0: show_car_and_actions(session,sel)
    elif c=="3":
        e=input("能源类型: "); tops=get_top_cars_by_energy(e)
        for t in tops: print(f"[{t.car_id}] {t.brand.brand_name} {t.car_name} 评分:{t.avg_score} 价格:{t.price}")
        sel=input_int("输入 car_id 查看详情0返回: ",0)
        if sel!=0: show_car_and_actions(session,sel)

def handle_comment(session):
    if session['is_guest']: print("游客无法评论"); return
    car_id=input_int("输入 car_id: "); star=input_int("评分1-5: ",1,5); content=input("评论内容: ")
    add_or_update_comment(session['user_id'],car_id,content,star); print("评论成功")

def handle_favorites(session):
    if session['is_guest']: print("游客无收藏"); return
    favs=list_favorites(session['user_id'])
    for f in favs: print(f"[{f.car.car_id}] {f.car.brand.brand_name} {f.car.car_name} 价格:{f.car.price} 评分:{f.car.avg_score}")
    sel=input_int("输入 car_id 查看详情0返回: ",0)
    if sel!=0: show_car_and_actions(session,sel)

if __name__=="__main__":
    with app.app_context():
        while True:
            session = show_login_menu()
            main_menu(session)
