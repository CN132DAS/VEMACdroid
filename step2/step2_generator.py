import os
from openai import OpenAI
import time
import base64
import json

from step2_executor import universal_image_path


YOUR_API_KEY = "sk-8d76c606c85b47278e926692d02c2772"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL = "qwen3.6-plus"

source_directory_path = "step2_text_prompt/"
result_directory_path = "result_text/"
image_directory_path = "image_cache/"

prompt:str = ""
output_text:list[str] = []

cnt = 0

client = ""

def encode_image_to_base64(image_path):
    if not os.path.exists(image_path):
        print(f"图片文件不存在: {image_path}")
        return None
    try:
        with open(image_path, 'rb') as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except Exception as e:
        print(f"编码图片失败 {image_path}: {str(e)}")
        return None

def get_ans(messages):
    global client
    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=1024,
        temperature=0.4,
        messages = messages
    )
    real_ans = response.choices[0].message.content
    return real_ans

def solve(image_path,widget_uxml):
    global cnt,output_text
    if cnt == 0:
        real_content_lines = prompt + "You haven't made any actions.\n"
    else:
        real_content_lines = prompt + "You have previously made an action of {}\n".format(output_text[cnt-1])
    real_content_lines = real_content_lines + "Info about all current widgets:\n{}".format(widget_uxml)
    message_content = [{"type": "text", "text": real_content_lines}]
    image_base64 = encode_image_to_base64(image_path)
    message_content.append({
        "type": "image_url",
        "image_url": f"data:image/jpeg;base64,{image_base64}"
    })
    
    messages = [{"role": "user", "content": message_content}]
    real_ans = get_ans(messages)
    output_text.append(real_ans)
    cnt = cnt + 1
    return real_ans

def preload()->bool:
    global prompt,client
    if not os.path.exists(source_directory_path):
        print(f"目录 '{source_directory_path}' 不存在，停止执行后续步骤。")
        return False
    if not os.path.exists(result_directory_path):
        os.makedirs(result_directory_path)
        print(f"目录 '{result_directory_path}' 不存在，已创建。")
    if not os.path.exists(image_directory_path):
        os.makedirs(image_directory_path)
        print(f"目录 '{image_directory_path}' 不存在，已创建。")
    else:
        for old_pic_name in os.listdir(image_directory_path):
            old_pic_path = os.path.join(image_directory_path, old_pic_name)
            if os.path.isfile(old_pic_path):
                os.remove(old_pic_path)
    prompt_path = os.path.join(source_directory_path,"prompt.txt")
    with open(prompt_path,"r",encoding="utf-8") as file:
        prompt = file.read()
    app_info_path = os.path.join(source_directory_path,"info.txt")
    with open(app_info_path,"r",encoding="utf-8") as file:
        info = json.load(file)
        general_logic_path = os.path.join(source_directory_path,"general_logic.txt")
        with open(general_logic_path,"r",encoding="utf-8") as file_:
            general_logic = file_.read()
            prompt = prompt.format(function_type=info['function_type'],app_type=info['app_type'],general_logic = general_logic)+"\n"
    client = OpenAI(
        api_key=YOUR_API_KEY,
        base_url=BASE_URL
    )
    return True

def output():
    output = ""
    for line in output_text:
        output = output + (line+"\n")
    with open(os.path.join(result_directory_path,"output.txt"),"w") as file:
        file.write(output)

def generate(pic_num:int,widget_uxml)->str:
    image_path = universal_image_path.format(pic_num)
    return solve(image_path,widget_uxml)