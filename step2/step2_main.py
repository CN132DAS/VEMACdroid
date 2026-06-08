from time import sleep

import step2_generator as generator
import step2_executor as executor

def main():
    if not generator.preload():
        return
    device = executor.Device()
    pic_num = 0
    while True:
        device.screenshot(pic_num)
        widget_uxml = device.simplify_hierarchy()
        print(f"生成cmd_{pic_num}")
        try:
            cmd = generator.generate(pic_num,widget_uxml)
            print(cmd)
            if cmd == "Abort.":
                break
            result = device.parseAndExecute(cmd)
            if result != 0:
                break
        except Exception as e:
            generator.output_text.append(str(e))
            break
        sleep(4)
        print(f"cmd_{pic_num}执行完毕")
        pic_num = pic_num+1       
    generator.output()

def printPage():
    device = executor.Device()
    print(device.simplify_hierarchy())

def test():
    device = executor.Device()
    while True:
        cmd = input()
        if cmd == "":
            break
        device.parseAndExecute(cmd)

if __name__ == "__main__":
    # test()
    # printPage()
    main()
