#!/bin/bash

# 执行 step1_decoder_craftdroid.py
echo "正在执行 step1_decoder.py..."
python step1_decoder.py

# 检查上一个命令是否成功执行
if [ $? -eq 0 ]; then
    echo "step1_decoder.py 执行成功。"

    # 执行 step1_generator_craftdroid.py
    echo "正在执行 step1_generator.py..."
    python step1_generator.py

    # 检查上一个命令是否成功执行
    if [ $? -eq 0 ]; then
        echo "step1_generator.py 执行成功。"
    else
        echo "step1_generator.py 执行失败。"
        exit 1
    fi
else
    echo "step1_decoder.py 执行失败。"
    exit 1
fi

echo "step1中所有步骤执行完毕。"