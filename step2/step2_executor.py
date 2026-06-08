import re
import time
from lxml import etree
import xml.etree.ElementTree as ET

import uiautomator2 as u2

universal_image_path = "image_cache/pic_{}.jpg"

class Device:
    def __init__(self):
        try:
            self.device = u2.connect()
        except ConnectionError:
            print("无法连接到安卓设备")

    def screenshot(self,pic_num:int):
        self.device.screenshot().save(universal_image_path.format(pic_num))
        
    def parseAndExecute(self, cmd: str)->int:
        if not cmd:
            return -1

        if cmd in ("Success", "Fail", "Failed to locate element"):
            return -2
        
        if cmd.endswith("Success"):
            return -2

        parts = self._split_command(cmd)
        if not parts:
            return -3

        action = parts[0].lower()

        if action == "click":
            if len(parts) != 3:
                raise ValueError(f"Invalid click command: {cmd}")
            loc_type, loc_val = parts[1], self._strip_quotes(parts[2])
            self._click(loc_type, loc_val)

        elif action == "input":
            if len(parts) != 4:
                raise ValueError(f"Invalid input command: {cmd}")
            text = self._strip_quotes(parts[1])
            loc_type, loc_val = parts[2], self._strip_quotes(parts[3])
            self._input(text, loc_type, loc_val)

        elif action == "clear":
            if len(parts) != 3:
                raise ValueError(f"Invalid clear command: {cmd}")
            loc_type, loc_val = parts[1], self._strip_quotes(parts[2])
            self._clear(loc_type, loc_val)

        elif action == "swipe":
            if len(parts) == 2:
                direction = parts[1].lower()
                self._swipe_direction(direction)
            elif len(parts) == 5:
                x1, y1, x2, y2 = map(int, parts[1:5])
                self.device.swipe(x1, y1, x2, y2)
            else:
                raise ValueError(f"Invalid swipe command: {cmd}")

        elif action == "wait":
            if len(parts) != 2:
                raise ValueError(f"Invalid wait command: {cmd}")
            seconds = float(parts[1])
            time.sleep(seconds)

        elif action == "press":
            if len(parts) != 2:
                raise ValueError(f"Invalid press command: {cmd}")
            key = parts[1].lower()
            self.device.press(key)

        elif action == "assert":
            if len(parts) != 3:
                raise ValueError(f"Invalid assert command: {cmd}")
            loc_type, loc_val = parts[1], self._strip_quotes(parts[2])
            self._assert_exists(loc_type, loc_val)

        else:
            raise ValueError(f"Unknown action: {action}")
        return 0

    def _split_command(self, cmd_str: str) -> list[str]:
        tokens = []
        current = []
        in_quotes = False
        for ch in cmd_str:
            if ch == '"':
                in_quotes = not in_quotes
                if not in_quotes:
                    tokens.append(''.join(current))
                    current = []
            elif ch == ' ' and not in_quotes:
                if current:
                    tokens.append(''.join(current))
                    current = []
            else:
                current.append(ch)
        if current:
            tokens.append(''.join(current))
        return tokens

    def _strip_quotes(self, s: str) -> str:
        if s.startswith('"') and s.endswith('"'):
            return s[1:-1]
        return s

    def _get_selector(self, loc_type: str, loc_val: str):
        if loc_type == "text":
            return self.device(text=loc_val)
        elif loc_type == "resourceId":
            return self.device(resourceId=loc_val)
        elif loc_type == "className":
            return self.device(className=loc_val)
        elif loc_type == "description":
            return self.device(description=loc_val)
        elif loc_type == "xpath":
            return self.device.xpath(loc_val)
        elif loc_type == "position":
            return None
        else:
            raise ValueError(f"Unsupported locator type: {loc_type}")

    def _click(self, loc_type: str, loc_val: str):
        if loc_type == "position":
            x, y = map(float, loc_val.split(','))
            self.device.click(x, y)
        else:
            selector = self._get_selector(loc_type, loc_val)
            if not selector.exists:
                raise RuntimeError(f"Failed to locate element: {loc_type}='{loc_val}'")
            selector.click()

    def _input(self, text: str, loc_type: str, loc_val: str):
        selector = self._get_selector(loc_type, loc_val)
        if not selector.exists:
            raise RuntimeError(f"Failed to locate element: {loc_type}='{loc_val}'")
        self.device.set_fastinput_ime(True)
        selector.send_keys(text)
        self.device.set_fastinput_ime(False)

    def _clear(self, loc_type: str, loc_val: str):
        selector = self._get_selector(loc_type, loc_val)
        if not selector.exists:
            raise RuntimeError(f"Failed to locate element: {loc_type}='{loc_val}'")
        selector.clear_text()

    def _swipe_direction(self, direction: str):
        w, h = self.device.window_size()
        mid_x = w // 2
        mid_y = h // 2
        if direction == "up":
            self.device.swipe(mid_x, int(h * 0.8), mid_x, int(h * 0.2))
        elif direction == "down":
            self.device.swipe(mid_x, int(h * 0.2), mid_x, int(h * 0.8))
        elif direction == "left":
            self.device.swipe(int(w * 0.8), mid_y, int(w * 0.2), mid_y)
        elif direction == "right":
            self.device.swipe(int(w * 0.2), mid_y, int(w * 0.8), mid_y)
        else:
            raise ValueError(f"Invalid swipe direction: {direction}")

    def _assert_exists(self, loc_type: str, loc_val: str):
        if loc_type == "position":
            return
        selector = self._get_selector(loc_type, loc_val)
        if not selector.exists:
            raise AssertionError(f"Assertion failed: element {loc_type}='{loc_val}' not found")
        
    def simplify_hierarchy(self):
        width, height = self.device.window_size()
        if width == 0 or height == 0:
            width, height = 1080, 1920 

        xml_str = self.device.dump_hierarchy()
        root = ET.fromstring(xml_str)

        lines = []

        def is_clickable(node):
            return node.get('clickable', 'false').lower() == 'true'

        def is_inputable(node):
            class_name = node.get('class', '')
            input_classes = ('EditText', 'TextField', 'AutoCompleteTextView', 
                            'MultiAutoCompleteTextView', 'SearchView$SearchAutoComplete')
            if any(cls in class_name for cls in input_classes):
                return True
            if node.get('inputType') is not None or node.get('input-type') is not None:
                return True
            if node.get('password', 'false').lower() == 'true':
                return True
            
            return False    

        def get_priority_info(node):
            """返回 (类型, 值) 元组，按优先级 text > resourceId > className"""
            text = node.get('text', '').strip()
            if text:
                return ('text', text)
            res_id = node.get('resource-id', '').strip()
            if res_id:
                return ('resourceId', res_id)
            class_name = node.get('class', '')
            if class_name:
                return ('className', class_name)
            return None

        def get_position(node):
            """返回中心点百分比坐标字符串 'x,y'"""
            bounds = node.get('bounds', '')
            if bounds:
                nums = list(map(int, re.findall(r'\d+', bounds)))
                if len(nums) == 4:
                    left, top, right, bottom = nums
                    cx = (left + right) / 2 / width
                    cy = (top + bottom) / 2 / height
                    return f"{cx:.2f},{cy:.2f}"
            return None

        def traverse(node):
            visible = node.get('visible', 'true').lower() == 'true'
            if not visible:
                return

            clickable = is_clickable(node)
            inputable = is_inputable(node)

            if clickable or inputable:
                info = get_priority_info(node)
                if info:
                    typ, val = info
                    pos = get_position(node)
                    if pos is None:
                        pos = "0.00,0.00" 
                    op = "inputable" if inputable else "clickable"
                    lines.append(f"{op} {typ}:{val} {pos}")
            for child in node:
                traverse(child)

        traverse(root)
        return '\n'.join(lines)