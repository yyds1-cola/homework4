import cv2
import numpy as np

class ArmorDetector:
    def __init__(self):
        # 【封装属性】：将原来写死在代码里的参数提取为类的属性，方便后续调参和维护
        self.lower_red1 = np.array([0, 50, 80])
        self.upper_red1 = np.array([20, 255, 255])
        self.lower_red2 = np.array([160, 50, 80])
        self.upper_red2 = np.array([180, 255, 255])
        
        self.kernel_vertical = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1))
        self.min_light_area = 40
        self.light_aspect_ratio = 2.0
        
        self.max_cy_diff_ratio = 0.4
        self.max_h_ratio = 1.25
        self.min_gap_ratio = 1.2
        self.max_gap_ratio = 2.8
        self.max_angle_diff = 8

    def preprocess_image(self, img):
        """将颜色提取和形态学操作合并为一个行为（预处理）"""
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        
        mask1 = cv2.inRange(hsv, self.lower_red1, self.upper_red1)
        mask2 = cv2.inRange(hsv, self.lower_red2, self.upper_red2)
        mask = cv2.bitwise_or(mask1, mask2)
        
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel_vertical)
        return mask

    def find_lights(self, mask):
        """提取灯带轮廓，返回灯带信息的列表"""
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        light_bars = []
        
        for contour in contours:
            if cv2.contourArea(contour) < self.min_light_area:
                continue
                
            rect = cv2.minAreaRect(contour)
            (cx, cy), (w, h), angle = rect
            
            if w > h:
                w, h = h, w
                angle += 90
                
            if h > 20 and h > w * self.light_aspect_ratio:
                box = cv2.boxPoints(rect)
                box = np.intp(box)
                light_bars.append({
                    'cx': int(cx), 'cy': int(cy),
                    'w': w, 'h': h,
                    'angle': angle,
                    'box': box
                })
        return light_bars

    def match_armors(self, light_bars):
        """灯带配对逻辑"""
        valid_armors = []
        for i in range(len(light_bars)):
            for j in range(i + 1, len(light_bars)):
                bar1 = light_bars[i]
                bar2 = light_bars[j]
                
                if bar1['cx'] > bar2['cx']:
                    bar1, bar2 = bar2, bar1

                if abs(bar1['cy'] - bar2['cy']) > max(bar1['h'], bar2['h']) * self.max_cy_diff_ratio:
                    continue
                
                if max(bar1['h'], bar2['h']) / min(bar1['h'], bar2['h']) > self.max_h_ratio:
                    continue

                gap = bar2['cx'] - bar1['cx']
                avg_h = (bar1['h'] + bar2['h']) / 2
                if gap < avg_h * self.min_gap_ratio or gap > avg_h * self.max_gap_ratio: 
                    continue

                a1, a2 = bar1['angle'], bar2['angle']
                angle_diff = abs(a1 - a2)
                if angle_diff > 90: angle_diff = 180 - angle_diff
                if angle_diff > self.max_angle_diff:
                    continue

                all_points = np.vstack((bar1['box'], bar2['box']))
                x, y, w, h = cv2.boundingRect(all_points)
                valid_armors.append({
                    'x': x, 'y': y, 'w': w, 'h': h,
                    'area': w * h
                })
        return valid_armors

    def draw_results(self, img, light_bars, valid_armors):
        """【封装行为】：画出所有框，返回处理后的图像"""
        result_img = img.copy()
        
        # 1. 画出所有灯带
        for bar in light_bars:
            cv2.drawContours(result_img, [bar['box']], 0, (255, 255, 0), 2)
            cv2.putText(result_img, "light", (int(bar['cx']) - 15, int(bar['cy']) - int(bar['h']/2) - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
            
        # 2. 画出最完美的装甲板（如果有的话）
        if valid_armors:
            valid_armors.sort(key=lambda a: a['area'], reverse=True)
            best_armor = valid_armors[0]
            x, y, w, h = best_armor['x'], best_armor['y'], best_armor['w'], best_armor['h']
            
            pad = 5 
            x = max(0, x - pad)
            y = max(0, y - pad)
            w += pad * 2
            h += pad * 2
            
            cv2.rectangle(result_img, (x, y), (x + w, y + h), (255, 0, 255), 2)
            cv2.putText(result_img, "board", (x, y - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)
            
            center_x = x + w // 2
            center_y = y + h // 2
            cv2.circle(result_img, (center_x, center_y), 4, (0, 0, 255), -1)
            cv2.putText(result_img, f"({center_x}, {center_y})", (x, y - 8), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            
        return result_img

    def detect(self, img):
        """统合所有步骤的主流程"""
        mask = self.preprocess_image(img)
        light_bars = self.find_lights(mask)
        valid_armors = self.match_armors(light_bars)
        result_img = self.draw_results(img, light_bars, valid_armors)
        return result_img, mask

# ==========================================
# 实例化与测试（这里使用视频流）
# ==========================================
if __name__ == "__main__":
    # 实例化 Detector 类
    detector = ArmorDetector()
    
    # 使用视频流（0代表默认摄像头，也可替换为视频文件路径，如 'test.mp4'）
    # 如果想测单张图片，可以改成 img = cv2.imread('big3.jpeg')
    cap = cv2.VideoCapture(0) 
    
    if not cap.isOpened():
        print("无法打开视频流")
        exit()

    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        # 调用类的方法进行识别
        result_frame, mask = detector.detect(frame)
        
        cv2.imshow("1. Red Mask", mask)
        cv2.imshow("2. Result", result_frame)
        
        # 按 'q' 键退出循环
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()