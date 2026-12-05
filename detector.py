import cv2
import numpy as np

# ==========================================
# 1. 配置中心 (解决调参写死的问题)
# ==========================================
class ArmorConfig:
    def __init__(self, config_name="default"):
        # 默认配置：针对常规光照下的红方装甲板
        self.params = {
            "lower_red1": [0, 50, 80],
            "upper_red1": [20, 255, 255],
            "lower_red2": [160, 50, 80],
            "upper_red2": [180, 255, 255],
            "kernel_size": (3, 1),
            "min_light_area": 40,
            "light_aspect_ratio": 2.0,
            "max_cy_diff_ratio": 0.4,
            "max_h_ratio": 1.25,
            "min_gap_ratio": 1.2,
            "max_gap_ratio": 2.8,
            "max_angle_diff": 8
        }
        
        # 场景二：暗光环境（示例，可外部传入覆盖）
        if config_name == "low_light":
            self.params["lower_red1"] = [0, 30, 50] # 降低饱和度和亮度阈值
            self.params["min_light_area"] = 20      # 面积要求放低

    def get(self, key):
        return self.params.get(key)

# ==========================================
# 2. 视频源封装类 (解决场景切换粗糙的问题)
# ==========================================
class VideoStream:
    def __init__(self, source=0):
        """
        source: 0 表示默认摄像头; "path.mp4" 表示视频文件; "path.jpg" 表示图片
        """
        self.source = source
        self.is_image = isinstance(source, str) and source.lower().endswith(('.png', '.jpg', '.jpeg'))
        
        if self.is_image:
            self.img = cv2.imread(self.source)
            if self.img is None:
                raise ValueError(f"无法读取图片: {source}")
        else:
            self.cap = cv2.VideoCapture(self.source)
            if not self.cap.isOpened():
                raise ValueError(f"无法打开视频流: {source}")

    def read(self):
        if self.is_image:
            return self.img.copy(), True # 图片只读一次
        else:
            return self.cap.read()

    def release(self):
        if not self.is_image:
            self.cap.release()

# ==========================================
# 3. 核心检测器 (接收 Config，解耦算法与参数)
# ==========================================
class ArmorDetector:
    def __init__(self, config: ArmorConfig):
        self.cfg = config

    def preprocess(self, img):
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        lower1 = np.array(self.cfg.get("lower_red1"))
        upper1 = np.array(self.cfg.get("upper_red1"))
        lower2 = np.array(self.cfg.get("lower_red2"))
        upper2 = np.array(self.cfg.get("upper_red2"))
        
        mask1 = cv2.inRange(hsv, lower1, upper1)
        mask2 = cv2.inRange(hsv, lower2, upper2)
        mask = cv2.bitwise_or(mask1, mask2)
        
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, self.cfg.get("kernel_size"))
        return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    def find_lights(self, mask):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        light_bars = []
        for contour in contours:
            if cv2.contourArea(contour) < self.cfg.get("min_light_area"):
                continue
            rect = cv2.minAreaRect(contour)
            (cx, cy), (w, h), angle = rect
            if w > h:
                w, h = h, w
                angle += 90
            if h > 20 and h > w * self.cfg.get("light_aspect_ratio"):
                box = cv2.boxPoints(rect)
                box = np.intp(box)
                light_bars.append({
                    'cx': int(cx), 'cy': int(cy), 'w': w, 'h': h, 'angle': angle, 'box': box
                })
        return light_bars

    def match_armors(self, light_bars):
        valid_armors = []
        for i in range(len(light_bars)):
            for j in range(i + 1, len(light_bars)):
                bar1 = light_bars[i]
                bar2 = light_bars[j]
                if bar1['cx'] > bar2['cx']:
                    bar1, bar2 = bar2, bar1

                # 读取 Config 进行约束
                if abs(bar1['cy'] - bar2['cy']) > max(bar1['h'], bar2['h']) * self.cfg.get("max_cy_diff_ratio"):
                    continue
                if max(bar1['h'], bar2['h']) / min(bar1['h'], bar2['h']) > self.cfg.get("max_h_ratio"):
                    continue

                gap = bar2['cx'] - bar1['cx']
                avg_h = (bar1['h'] + bar2['h']) / 2
                if gap < avg_h * self.cfg.get("min_gap_ratio") or gap > avg_h * self.cfg.get("max_gap_ratio"): 
                    continue

                a1, a2 = bar1['angle'], bar2['angle']
                angle_diff = abs(a1 - a2)
                if angle_diff > 90: angle_diff = 180 - angle_diff
                if angle_diff > self.cfg.get("max_angle_diff"):
                    continue

                all_points = np.vstack((bar1['box'], bar2['box']))
                x, y, w, h = cv2.boundingRect(all_points)
                valid_armors.append({'x': x, 'y': y, 'w': w, 'h': h, 'area': w * h})
        return valid_armors

    def process(self, img):
        """对外暴露的统一处理接口"""
        mask = self.preprocess(img)
        light_bars = self.find_lights(mask)
        valid_armors = self.match_armors(light_bars)
        result_img = self.draw_results(img, light_bars, valid_armors)
        return result_img, mask

    def draw_results(self, img, light_bars, valid_armors):
        result_img = img.copy()
        for bar in light_bars:
            cv2.drawContours(result_img, [bar['box']], 0, (255, 255, 0), 2)
            cv2.putText(result_img, "light", (int(bar['cx']) - 15, int(bar['cy']) - int(bar['h']/2) - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
            
        if valid_armors:
            valid_armors.sort(key=lambda a: a['area'], reverse=True)
            best = valid_armors[0]
            x, y, w, h = best['x'], best['y'], best['w'], best['h']
            pad = 5 
            x, y, w, h = max(0, x - pad), max(0, y - pad), w + pad*2, h + pad*2
            
            cv2.rectangle(result_img, (x, y), (x + w, y + h), (255, 0, 255), 2)
            cv2.putText(result_img, "board", (x, y - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)
            
            cx, cy = x + w // 2, y + h // 2
            cv2.circle(result_img, (cx, cy), 4, (0, 0, 255), -1)
            cv2.putText(result_img, f"({cx}, {cy})", (x, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        return result_img

# ==========================================
# 4. 主程序 
# ==========================================
def main():
    # 1. 根据需要选择配置（比如改天换一个 "low_light" 的场景）
    config = ArmorConfig("default") 
    
    # 2. 实例化检测器
    detector = ArmorDetector(config)
    
    # 3. 实例化视频源（可以换成 0, "test.mp4", "big3.jpeg"）
    stream = VideoStream(source="big3.jpeg") 
    
    try:
        while True:
            frame, ret = stream.read()
            if not ret:
                break
                
            # 图片只会返回一帧，所以处理完直接退出循环
            if stream.is_image:
                result_img, mask = detector.process(frame)
                cv2.imshow("Mask", mask)
                cv2.imshow("Result", result_img)
                cv2.waitKey(0) # 图片按任意键关闭
                break
            else:
                # 视频流处理
                result_img, mask = detector.process(frame)
                cv2.imshow("Result", result_img)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    finally:
        stream.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()