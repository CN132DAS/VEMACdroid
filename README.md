# 介绍
一个由MACdroid启发的基于图文多模态的GUI测试用例迁移模型。

step1由原模型改进而来。
# 如何使用
1.获取通用测试逻辑(以MACdroid的step1为例)

2.安装adb使得uiautomator2可以访问安卓设备(物理设备或者虚拟设备)

3.将通用逻辑放入step2/step2_text_prompt/general_logic.txt,
并修改info.txt内的内容

4.运行step2/step2_main.py