import os
import openai
import time
import re
import random

# ====================== 配置项 ======================
YOUR_API_KEY = "sk-8d76c606c85b47278e926692d02c2772"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL = "qwen3.6-plus"
API_KEY_POOL = [YOUR_API_KEY]  # API池

# 允许的动作列表
ALLOWED_ACTIONS = [
    "click", "system", "long", "swipe", "clear", "edit",
    "swipe right", "long press", "system back", "system enter"
]

# 错误类型描述
PROBLEM_TYPES = [
    "步骤行数超行",
    "步骤行数缺失",
    "没有给出特定步骤",
    "步骤出现or",
    "没有选择指定action",
    "生成格式不对",
    "生成重复步骤",
    "最后一步提前出现"
]

# 生成参数
MAX_RETRY_PER_FILE = 15    # 单个文件最大重试次数
AI_REQUEST_DELAY = 30      # AI请求间隔（秒）
MAX_STEP_RATIO = 1.5       # 最大步数倍数

# ====================== 工具函数 ======================
def get_ai_response(api_index, messages):
    """调用AI接口获取回答"""
    time.sleep(AI_REQUEST_DELAY)
    client = openai.OpenAI(
        api_key=API_KEY_POOL[api_index],
        base_url=BASE_URL
    )
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=1024,
        temperature=0.4,
        extra_body={"enable_thinking": True},
        messages=messages
    )
    return response.choices[0].message.content.strip()

def switch_api_key(current_api_idx, request_count):
    """自动轮换API + 重置计数"""
    request_count += 1
    if request_count > 10:
        current_api_idx = (current_api_idx + 1) % len(API_KEY_POOL)
        request_count = 1
    return current_api_idx, request_count

def get_step_limits(content):
    """提取最大/最小步数限制"""
    pattern = re.compile(r"Test Steps from .+?\n((?:\d+\..+?\n)+)", re.DOTALL)
    matches = pattern.findall(content)
    if not matches:
        return 0, 0
    step_counts = [len(re.findall(r"\d+\.", m)) for m in matches]
    max_steps = max(step_counts) * MAX_STEP_RATIO
    min_steps = min(step_counts)
    return max_steps, min_steps

# ====================== 核心校验函数 ======================
def check_steps(template_content, generated_ans, prompt_type):
    """
    校验AI生成的步骤是否符合要求
    返回：错误码(0=合格)、修正后的提示词
    """
    error_flag = 0
    updated_prompt = template_content
    ans_lines = [line.strip() for line in generated_ans.splitlines() if line.strip()]
    max_allowed, min_required = get_step_limits(template_content)

    # 1. 步数超过上限
    if max_allowed and len(ans_lines) > max_allowed:
        error_flag = 1
        tip = f"\n【错误】步骤行数超过上限 {max_allowed}，请精简\n"
        updated_prompt += tip

    # 2. 步数不足下限
    elif min_required and len(ans_lines) < min_required:
        error_flag = 2
        tip = f"\n【错误】步骤行数不足 {min_required}，请补全\n"
        updated_prompt += tip

    # 3. 包含 vague 词 specific
    elif "specific" in generated_ans.lower():
        error_flag = 3
        tip = "\n【错误】禁止使用'specific'，请生成具体内容\n"
        updated_prompt += tip

    # 4. 包含 or 选择
    elif re.search(r'\bor\n', generated_ans, re.I):
        error_flag = 4
        print(f"问题{error_flag}: {PROBLEM_TYPES[error_flag-1]}")

    # 5~8：格式、动作、重复、最后一步提前
    else:
        if prompt_type == "key":
            event_pattern = re.compile(r"^\d+\.\s+<Type:event><Action:.*><View:.*><Input:.*>\s*$")
            assert_pattern = re.compile(r"^\d+\.\s+<Type:assertion><Action:.*><View:.*><Condition:.*>\s*$")
        else:
            event_pattern = re.compile(r'^(\d+)\. \(Event\) (\w+)')
            assert_pattern = re.compile(r'^(\d+)\. \(Assertion\) (\w+)')

        # 5. 格式错误 & 动作不合法
        for line in ans_lines:
            e_match = event_match(line, prompt_type)
            a_match = assert_match(line, prompt_type)

            if not e_match and not a_match:
                error_flag = 6
                updated_prompt += f"\n【错误】格式不对：{line}\n"
                break

            action = get_action_from_line(line, e_match, a_match, prompt_type)
            if e_match and action not in ALLOWED_ACTIONS:
                error_flag = 5
                updated_prompt += f"\n【错误】动作不合法：{line}\n"
                break
            if a_match and action != "check":
                error_flag = 5
                print(f"问题{error_flag}: 断言动作必须是check")
                break

        if error_flag != 0:
            return error_flag, updated_prompt

        # 7. 重复步骤（排除系统返回键）
        unique_contents = set()
        duplicate_list = []
        for line in ans_lines:
            content = re.sub(r"^\d+\.", "", line).strip().lower()
            if any(key in content for key in ["system back", "system enter"]):
                continue
            if content in unique_contents:
                duplicate_list.append(content)
            unique_contents.add(content)
        if duplicate_list:
            error_flag = 7
            print(f"问题{error_flag}: 重复步骤 {duplicate_list}")

        # 8. 最后一步提前出现（修复版）
        template_lines = [l.strip() for l in template_content.splitlines() if l.strip()]
        last_step = None
        for l in reversed(template_lines):
            if l.strip().startswith(("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.")):
                last_step = re.sub(r"^\d+\.", "", l).strip().lower()
                break
        if last_step:
            for line in ans_lines[:-1]:
                line_clean = re.sub(r"^\d+\.", "", line).strip().lower()
                if last_step in line_clean:
                    error_flag = 8
                    print(f"问题{error_flag}: 最后一步提前出现")
                    break

    # 打印错误日志
    if error_flag != 0:
        print(f"→ 错误{error_flag}: {PROBLEM_TYPES[error_flag-1]}")
        print("生成内容：\n", generated_ans, "\n")

    return error_flag, updated_prompt

# ====================== 辅助匹配函数 ======================
def event_match(line, prompt_type):
    if prompt_type == "key":
        return re.match(r"^\d+\.\s+<Type:event>", line)
    return re.match(r'^\d+\. \(Event\)', line)

def assert_match(line, prompt_type):
    if prompt_type == "key":
        return re.match(r"^\d+\.\s+<Type:assertion>", line)
    return re.match(r'^\d+\. \(Assertion\)', line)

def get_action_from_line(line, e_match, a_match, prompt_type):
    try:
        if prompt_type == "key":
            return line.split("Action:")[1].split(">")[0].strip().lower()
        else:
            return line.split()[2].lower()
    except:
        return ""

# ====================== 主处理逻辑 ======================
def process_single_file(filename, input_path, output_path, prompt_type):
    """处理单个文件：读取 → 生成 → 校验 → 保存"""
    api_idx = random.randint(0, len(API_KEY_POOL)-1)
    req_cnt = 0

    # 读取模板
    try:
        with open(input_path, "r", encoding="utf-8") as f:
            template = f.read().strip()
    except Exception as e:
        print(f"读取失败 {filename}: {e}")
        return

    # 如果已有结果，先校验
    current_ans = ""
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                current_ans = f.read().strip()
            err, _ = check_steps(template, current_ans, prompt_type)
            if err == 0:
                print(f"✅ {filename} 已存在合格结果，跳过")
                return
        except:
            pass

    # 重试生成
    retry = 0
    final_prompt = template
    while retry < MAX_RETRY_PER_FILE:
        retry += 1
        print(f"\n🔄 {filename} 第 {retry} 次生成...")

        # 轮换API
        api_idx, req_cnt = switch_api_key(api_idx, req_cnt)

        # 调用AI
        try:
            current_ans = get_ai_response(api_idx, [{"role": "user", "content": final_prompt}])
        except Exception as e:
            print(f"AI调用失败: {e}")
            continue

        # 校验
        err, final_prompt = check_steps(template, current_ans, prompt_type)
        if err == 0:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(current_ans)
            print(f"✅ {filename} 生成完成！")
            return

    # 超过最大重试，记录问题文件
    with open("problem.txt", "a", encoding="utf-8") as f:
        f.write(f"{filename}\n")
    print(f"❌ {filename} 重试超限，已记录到 problem.txt")

# ====================== 入口 ======================
def main():
    INPUT_DIR = "paser/"
    OUTPUT_DIR = "result_paser/"
    PROMPT_MODE = "text"

    if not os.path.exists(INPUT_DIR):
        print(f"目录 {INPUT_DIR} 不存在！")
        return
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 遍历文件
    files = sorted([f for f in os.listdir(INPUT_DIR) if f.endswith(".txt") and "example" not in f])
    print(f"待处理文件数：{len(files)}")

    for file in files:
        in_path = os.path.join(INPUT_DIR, file)
        out_path = os.path.join(OUTPUT_DIR, file)
        process_single_file(file, in_path, out_path, PROMPT_MODE)

if __name__ == "__main__":
    main()