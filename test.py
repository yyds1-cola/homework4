# 1. 基类：Plant (植物)
class Plant:
    def __init__(self, name, cost):
        # 【封装】：使用私有属性隐藏内部数据，通过方法访问
        self.__name = name
        self.__cost = cost
        self.__x = 0
        self.__y = 0

    # 提供 getter 方法访问私有属性 (体现封装)
    @property
    def name(self):
        return self.__name

    @property
    def cost(self):
        return self.__cost

    # 共性：所有植物共用同一套放置方法
    def place(self, x, y):
        self.__x = x
        self.__y = y
        print(f"🌻 放置 [{self.name}] 到了坐标 ({self.__x}, {self.__y})，消耗 {self.cost} 阳光。")

    # 预留给子类重写的方法（体现多态的基础）
    def attack(self):
        pass


# 2. 子类：Nut (坚果家族) - 继承自 Plant
class Nut(Plant):
    # 【多态】：重写父类的 attack 方法，坚果不能攻击
    def attack(self):
        print(f"🥜 [{self.name}] 是防御植物，正在默默抗伤，无法攻击。")


# 具体的坚果（可以直接继承 Nut）
class WallNut(Nut):
    def __init__(self):
        super().__init__("普通坚果", 50)


class TallNut(Nut):
    def __init__(self):
        super().__init__("高坚果", 125)


# 3. 子类：Peashooter (豌豆射手家族) - 继承自 Plant
class Peashooter(Plant):
    def __init__(self, name, cost, damage):
        super().__init__(name, cost)
        self.__damage = damage  # 【封装】：伤害数值私有化

    @property
    def damage(self):
        return self.__damage

    # 【多态】：重写父类的 attack 方法，豌豆射手可以攻击
    def attack(self):
        print(f"🌱 [{self.name}] 发射普通子弹，造成 {self.damage} 点伤害。")


# 具体的豌豆射手
class NormalPeashooter(Peashooter):
    def __init__(self):
        super().__init__("普通豌豆射手", 100, 20)


# 具体的冰冻射手 - 继承自 Peashooter
class SnowPeashooter(Peashooter):
    def __init__(self):
        super().__init__("寒冰射手", 175, 20)

    # 【多态】：再次重写 attack 方法，增加冰冻特效
    def attack(self):
        # 调用父类 Peashooter 的 attack 方法保留基础伤害
        super().attack()
        # 增加自己独特的冰冻行为
        print(f"❄️ 并且 [{self.name}] 附加了冰冻减速效果！")


# ==========================================
# 4. 测试代码：体现多态的魅力
# ==========================================
if __name__ == "__main__":
    print("--- 植物们准备就绪 ---")
    
    # 创建不同植物的实例
    plant_list = [
        WallNut(),
        TallNut(),
        NormalPeashooter(),
        SnowPeashooter()
    ]

    # 统一调用放置方法
    for i, plant in enumerate(plant_list):
        plant.place(x=i, y=0)
    
    print("\n--- 僵尸来袭，植物开始行动！---")
    
    # 【多态的核心体现】：
    # 我们不需要写 if-else 判断它是哪种植物，
    # 直接遍历列表调用 attack()，不同的植物会自动表现出它们自己的攻击（或不攻击）方式。
    for plant in plant_list:
        plant.attack()