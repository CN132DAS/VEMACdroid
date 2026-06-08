import pandas as pd
import numpy as np
import sys
import math
import re
import ast
import os
from lxml import etree

num = 0
min_cnt = 10
max_cnt = 0

step_data = pd.DataFrame()
function_dict = {
    'b11':'access website by URL',
    'b12':'back button of website',
    'b21':'add task',
    'b22':'remove task',
    'b31':'registration',
    'b32':'login',
    'b41':'search email by keywords',
    'b42':'send email with valid data',
    'b51':'calculator total bill with tip',
    'b52':'split tip'
}
category_dict = {
    'a1':'browser',
    'a2':'todo list',
    'a3':'shopping',  
    'a4':'mail client',
    'a5':'tip calculator'
}
file_path = "paser/example.txt"
with open(file_path, "r") as file:
    example_str = file.read()
    
#text特殊处理
def convert(idx, identifier):
    special_word_dict = {
        'Sign_in':'sign in',
        'sign_up':'sign up',
        'sign_in':'sign in',
        'signin':'sign in',
        'Sign_up':'sign up',
        'signup':'sign up',
        'Log_In':'log in',
        'Log_in':'log in',
        'login':'log in',
        '%':'percent',
        '#':'number',
        'et':'edit text',
        'edittext':'edit text',
        'btn':'button',
        'bt':'button',
        'tv':'text view',
        'textview':'text view',
        'fab':''
    }
    identifier = identifier.replace("\"","").replace("ICST","icst") 
   
    for text in identifier.split(" "):
        if text in special_word_dict:
            identifier = identifier.replace(text, special_word_dict[text])
    
    
    splitted = re.sub('([A-Z][a-z]+)', r' \1', re.sub('([A-Z]+)', r' \1' , identifier)).split() 
    text_feature_without_camel_case = '' 
    for revised_text in splitted:
        if '.com' in revised_text:
            revised_text = revised_text.split(".com")[0] + ".com" 
        if 'S.' in revised_text: # for a35
            revised_text = 'Smith'
        revised_text = revised_text.lower()
        if revised_text in special_word_dict:
            revised_text = special_word_dict[revised_text]
        text_feature_without_camel_case += revised_text + " "
    
    text_feature = text_feature_without_camel_case.replace("_"," ").replace("-", " ").replace("\\b", "").replace("todo", "to do").replace("$", "").replace(".0","").replace("sample.","sample").replace("to,", "to"). replace("do.", "do").strip()
    
    for text in text_feature.split(" "):
        if text in special_word_dict:
            text_feature = text_feature.replace(text, special_word_dict[text])
    
    return text_feature

def get_target(y):
    #1. (Event) Click a view ``sign in, login fragment sign in button''
    num = 0
    y.sort_values(by="tgt_index", inplace=True, ascending=True) 

    for i in y.index:
        step = ""
    
        if (y.loc[i]['type'] == 'gui'):
            str_type =  "(Event)"
        elif (y.loc[i]['type'] == 'oracle'):
            str_type =  "(Assertion)"
        else:
            num = num + 1
            step = '{}. '.format(num) + "(Event) system back"
            y.loc[i, 'step'] = step
            continue

        #view处理
        str_view = ""
        text = y.loc[i]['text']
        content_desc = y.loc[i]['content_desc']
        id = y.loc[i]['id']

        if (str(y.loc[i]['text']) != 'nan'):
            str_view = convert(y.loc[i]['tgt_app'], text)
        if (y.loc[i]['action'] != 'wait_until_text_presence' and y.loc[i]['action'] != 'wait_until_text_invisible'):
            if (str(y.loc[i]['content_desc']) != 'nan'):
                if (str_view != ""):
                    str_view += ", "
                str_view += convert(y.loc[i]['tgt_app'], content_desc)
            if (str(y.loc[i]['id']) != 'nan'):
                if (str_view != ""):
                    str_view += ", "
                id = id.split("/")[-1]
                str_view += convert(y.loc[i]['tgt_app'], id)
        
        if (str_view == ""):
            #print("str_view为空: ", y.loc[i]['tgt_app'], y.loc[i]['function'], y.loc[i]['tgt_index'])
            xpath = y.loc[i]['xpath']
            xpath = xpath.split(".")[-1]
            if ('[' in xpath):
                xpath = xpath.split("[")[0]
            str_view = "whose type is \"{}\"".format(xpath)
        else:
            str_view = "\"" + str_view + "\""
        
        #input处理   
        str_input = ""        
        if (str(y.loc[i]['input']) != "nan"):
            str_input = convert(y.loc[i]['tgt_app'], y.loc[i]['input'])
            str_input = " with " + "\"" + str_input + "\""
        
        
      
        #action处理
        if (y.loc[i]['action'] == 'click'):
            #click <Type:event><Action:click><View:xx><Input:none>
            num = num + 1
            step = '{}. '.format(num) + str_type + " Click a view " + str_view
        elif (y.loc[i]['action'] == 'long_press'):
            num = num + 1
            step = '{}. '.format(num) + str_type + " Long press a view " + str_view
        elif (y.loc[i]['action'] == 'swipe_right'):
            num = num + 1
            step = '{}. '.format(num) + str_type + " Swipe a view " + str_view + " to right"
        elif (y.loc[i]['action'] == 'send_keys' or y.loc[i]['action'] == 'send_keys_and_hide_keyboard'):
            num = num + 1
            step = '{}. '.format(num) + str_type + " Edit a view " + str_view + str_input
        elif (y.loc[i]['action'] == 'clear_and_send_keys' or y.loc[i]['action'] == 'clear_and_send_keys_and_hide_keyboard'):
            num = num + 1
            step = '{}. '.format(num) + str_type + " Clear a view " + str_view
            step += "\n"
            num = num + 1
            step += '{}. '.format(num) + str_type + " Edit a view " + str_view + str_input    
        elif (y.loc[i]['action'] == 'send_keys_and_enter'):
            #7.	对于send_keys_and_enter/ --<Type: event><Action:edit><View:xx><Input: xx>;
            # <Type: event><Action: system enter><View:none><Input:none>
            num = num + 1
            step = '{}. '.format(num) + str_type + " Edit a view " + str_view + str_input
            step += "\n"
            num = num + 1
            step += '{}. '.format(num) + str_type + " system enter"
        elif (y.loc[i]['action'] == 'wait_until_element_presence'): 
            #8 wait_until_element_present/ <Type:assertion><Action:identify><View:xx><Condition:exist>
            num = num + 1
            step = '{}. '.format(num) + str_type + " Checkk a view " + str_view + " in the state"
        elif (y.loc[i]['action'] == 'wait_until_text_presence'):
            #9 wait_until_text_present/ <Type:assertion><Action:identify> <View:xx><Condition:exist>(
            num = num + 1
            step = '{}. '.format(num) + str_type + " Check a text " + str_view + " in the state"
        elif (y.loc[i]['action'] == 'wait_until_text_invisible'):
            num = num + 1
            step = '{}. '.format(num) + str_type + " Check a text " + str_view + " not in the state"

        y.loc[i, 'step'] = step
        if (step == ""):
            print("step为空: ", y.loc[i]['tgt_app'], y.loc[i]['function'], y.loc[i]['tgt_index'], y.loc[i]['action'])

    return y   
    

   

def solve(x):
    #按照tgtapp划分，处理不同的源app
    global example_str, min_cnt, max_cnt

    function = x.iloc[0]['function']
    target_group = x.groupby(['tgt_app'], group_keys=True).apply(get_target)

    target_col = x['tgt_app']
    target_col.drop_duplicates(keep='first',inplace=True)
    
    #language
    for i in target_col.index:
        app_name = target_col.loc[i]
        
        str = "You are a designer to summarize the general test step to test the {} functionality for {} apps\n".format(function_dict[function], category_dict[app_name[:2]])
        str += "Below are test steps for different {} apps need to be summarized\n".format(category_dict[app_name[:2]])
        paser = target_group[target_group['tgt_app'] != app_name] 
     
        last = ""
        cnt = 0
        for j in paser.index:
            if (paser.loc[j]['tgt_app'] != last):
                cnt = cnt + 1
                last = paser.loc[j]['tgt_app']
                str += "\n"
                str += "Test Steps from {} {} app\n".format(chr(cnt + 64), category_dict[app_name[:2]])
            
            step = paser.loc[j]['step']
            str += step
            str += "\n"                
        str += "\nOutput format:\n"
        str += "General test steps for testing {} functionality in {} apps:\n".format(function_dict[function], category_dict[app_name[:2]])
        str += "Note that, 1. please only output the general test steps without explanation; 2. Please include (Event) or (Assertion) label for each output step; 3. For (Event) step, you can only select one of the subsequent actions to describe the step: \"Click, System enter, System back, Long press, Swipe, Clear, Edit\"; 4. For (Assertion) step, you can only use \"check\" to describe the step; 5. If you use \"Edit\" to describe one step, you must give specific values based on the above mentioned test steps for different apps.\n\n"
        str += example_str
        str += "\nOutput:\n"
        str += "General test steps for testing {} functionality in {} apps:\n".format(function_dict[function], category_dict[app_name[:2]])
        
        min_cnt = min(cnt, min_cnt)
        max_cnt = max(cnt, max_cnt)

        if (cnt > 0):
            file_name = "paser/" + app_name + "_" + function + ".txt"
            file = open(file_name, 'w', encoding='utf-8')
            file.write(str)  
        else:
            print("无可用app: ", x.iloc[0]['app_name'], x.iloc[0]['function'])
        
    return x

def main():
    df = pd.read_csv('source_data.csv')
    result_group = df.groupby(['function'], group_keys=True).apply(solve)    
    

if __name__ == "__main__":
    main()
