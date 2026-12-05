import time
import threading
import queue
import os
import sys

# 解决 Windows 终端清屏和 ANSI 颜色问题
if os.name == 'nt':
    os.system('color')

def clear_screen():
    # 将光标移动到左上角，覆盖打印，避免闪烁
    sys.stdout.write("\033[H")
    sys.stdout.flush()

# ================= 1. 植物类架构 =================
class Plant:
    def __init__(self, name, cost, hp, char):
        self.name = name
        self.cost = cost
        self.hp = hp
        self.char = char  # 在终端显示的字符
        self.is_alive = True
        self.row = -1
        self.col = -1

    def on_tick(self, dt, game):
        pass

    def take_damage(self, damage):
        self.hp -= damage
        if self.hp <= 0:
            self.is_alive = False

class Sunflower(Plant):
    def __init__(self):
        super().__init__("向日葵", 50, 100, "🌻")
        self.timer = 0.0
        self.produce_interval = 5.0

    def on_tick(self, dt, game):
        self.timer += dt
        if self.timer >= self.produce_interval:
            game.add_sun(25)
            game.log(f"向日葵在[{self.row},{self.col}]产出了25阳光！")
            self.timer = 0.0

class Peashooter(Plant):
    def __init__(self):
        super().__init__("豌豆射手", 100, 100, "🌱")
        self.timer = 0.0
        self.attack_interval = 1.5

    def on_tick(self, dt, game):
        self.timer += dt
        if self.timer >= self.attack_interval:
            # 查找同一行右侧的僵尸
            targets = [z for z in game.zombies if z.row == self.row and z.col > self.col and z.is_alive]
            if targets:
                targets.sort(key=lambda z: z.col)
                target = targets[0]
                target.take_damage(20)
                self.timer = 0.0
                # 简易的子弹特效（直接扣血，输出日志）
                game.log(f"豌豆射手[{self.row},{self.col}]击中僵尸，造成20伤害！")

class Nut(Plant):
    def __init__(self):
        super().__init__("坚果墙", 50, 500, "🥜")

# ================= 2. 僵尸类 =================
class Zombie:
    def __init__(self, row):
        self.row = row
        self.col = 8.9  # 从最右侧进入
        self.hp = 100
        self.is_alive = True
        self.speed = 0.3  # 每秒移动0.3格
        self.eating = False

    def on_tick(self, dt, game):
        if not self.is_alive: return

        # 检查前方是否有植物
        current_col = int(round(self.col))
        if 0 <= current_col < 9:
            plant = game.grid[self.row][current_col]
            if plant and plant.is_alive:
                self.eating = True
                plant.take_damage(20 * dt)
                if not plant.is_alive:
                    game.grid[self.row][current_col] = None
                    game.log(f"警告！[{self.row},{current_col}]的植物被吃掉了！")
                return  # 正在吃植物，不移动
        
        self.eating = False
        self.col -= self.speed * dt
        if self.col < 0:
            game.game_over = True

    def take_damage(self, damage):
        self.hp -= damage
        if self.hp <= 0:
            self.is_alive = False

# ================= 3. 游戏主控类 =================
class Game:
    def __init__(self):
        self.total_sun = 150
        self.grid = [[None for _ in range(9)] for _ in range(5)]
        self.plants = []
        self.zombies = []
        self.game_over = False
        self.messages = []
        self.cmd_queue = queue.Queue()
        
        # 用于控制僵尸生成
        self.zombie_spawn_timer = 0
        self.zombie_spawn_interval = 8.0

    def log(self, msg):
        self.messages.append(msg)
        if len(self.messages) > 3: # 只保留最近3条消息
            self.messages.pop(0)

    def add_sun(self, amount):
        self.total_sun += amount

    def process_command(self, cmd_str):
        """解析玩家输入的指令，如: 2 0 sunflower"""
        parts = cmd_str.strip().split()
        if len(parts) != 3:
            self.log("指令格式错误！请输入: 行 列 植物名")
            return
        
        try:
            row, col = int(parts[0]), int(parts[1])
            plant_type = parts[2].lower()
        except ValueError:
            self.log("坐标必须是数字！")
            return

        if not (0 <= row < 5 and 0 <= col < 9):
            self.log("坐标越界！(0-4行, 0-8列)")
            return
        if self.grid[row][col] is not None:
            self.log("该位置已有植物！")
            return

        # 实例化植物
        plant = None
        if plant_type == "sunflower": plant = Sunflower()
        elif plant_type == "peashooter": plant = Peashooter()
        elif plant_type == "nut": plant = Nut()
        else:
            self.log("未知的植物种类！")
            return

        if self.total_sun < plant.cost:
            self.log(f"阳光不足！需要 {plant.cost}，当前 {self.total_sun}")
            return

        # 扣除阳光并放置
        self.total_sun -= plant.cost
        plant.row, plant.col = row, col
        self.grid[row][col] = plant
        self.plants.append(plant)
        self.log(f"成功种植 {plant.name} 在 [{row},{col}]")

    def update(self, dt):
        if self.game_over: return

        # 1. 更新植物
        for p in list(self.plants):
            if p.is_alive:
                p.on_tick(dt, self)
            else:
                self.plants.remove(p)

        # 2. 更新僵尸
        for z in list(self.zombies):
            if z.is_alive:
                z.on_tick(dt, self)
            else:
                self.zombies.remove(z)

        # 3. 生成新僵尸
        self.zombie_spawn_timer += dt
        if self.zombie_spawn_timer >= self.zombie_spawn_interval:
            import random
            new_row = random.randint(0, 4)
            self.zombies.append(Zombie(new_row))
            self.log(f"🧟 僵尸出现在第 {new_row} 行！")
            self.zombie_spawn_timer = 0.0

    def render(self):
        clear_screen()
        print("="*40)
        print(f"💰 阳光: {self.total_sun}   |   🧟 场上僵尸: {len(self.zombies)}")
        print("="*40)
        
        # 打印网格
        for r in range(5):
            row_str = f"行{r}|"
            for c in range(9):
                plant = self.grid[r][c]
                if plant and plant.is_alive:
                    row_str += f" {plant.char} "
                else:
                    # 检查有没有僵尸在这一格附近
                    z_here = any(z.is_alive and z.row == r and int(round(z.col)) == c for z in self.zombies)
                    if z_here:
                        row_str += " 🧟 "
                    else:
                        row_str += " . "
            print(row_str)
        print("-" * 40)

        # 打印僵尸精确坐标和距离
        if self.zombies:
            print("僵尸位置与状态：")
            for idx, z in enumerate(self.zombies):
                status = "正在啃咬植物" if z.eating else "正在移动"
                print(f"  [僵尸{idx}] 行{z.row} 坐标X: {z.col:.1f} (距左侧 {z.col:.1f}格) {status}")
        print("-" * 40)

        # 打印日志
        for msg in self.messages:
            print(f"💬 {msg}")
        
        print("\n指令 > ", end="", flush=True)

# ================= 4. 终端输入监听线程 =================
def input_listener(game):
    while not game.game_over:
        try:
            # 这里会阻塞，不会干扰主循环
            cmd = input() 
            game.cmd_queue.put(cmd)
        except EOFError:
            break

# ================= 5. 游戏主循环 =================
def main():
    game = Game()
    
    # 启动输入监听线程
    input_thread = threading.Thread(target=input_listener, args=(game,), daemon=True)
    input_thread.start()

    # 清屏准备开局
    os.system('cls' if os.name == 'nt' else 'clear')
    
    last_time = time.time()
    render_timer = 0.0

    try:
        while not game.game_over:
            current_time = time.time()
            dt = current_time - last_time
            last_time = current_time

            # 1. 处理玩家指令 (非阻塞)
            while not game.cmd_queue.empty():
                cmd = game.cmd_queue.get()
                game.process_command(cmd)

            # 2. 更新游戏逻辑
            game.update(dt)

            # 3. 控制渲染帧率 (每秒刷新4次画面，避免终端疯狂闪烁)
            render_timer += dt
            if render_timer >= 0.25: 
                game.render()
                render_timer = 0.0

            # 控制主循环频率，防止CPU占用100%
            time.sleep(0.01) 

    except KeyboardInterrupt:
        pass
    finally:
        game.game_over = True
        os.system('cls' if os.name == 'nt' else 'clear')
        print("游戏结束！")
        if any(z.col < 0 for z in game.zombies):
            print("💀 僵尸吃掉了你的脑子！你输了。")
        else:
            print("你存活了下来！")

if __name__ == "__main__":
    main()