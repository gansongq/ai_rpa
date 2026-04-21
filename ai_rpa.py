import json
from playwright.sync_api import sync_playwright
import os
from openai import OpenAI
import requests
from bs4 import BeautifulSoup
#点击后在输入框重输“ ”，在输入框输入北京天气，优化STEPS
# ====================== 配置 ======================
task = f'访问https://www.2345.com/?40026-0003，在输入框输入北京天气，,点击搜索按钮。'
url = 'https://www.2345.com/?40026-0003'
# task = '访问https://book.douban.com/tag/小说,采集数据，点击电子图书'
# url = 'https://book.douban.com/tag/小说'

client = OpenAI(
    api_key="你的apikey",#"你的apikey"
    base_url="https://api.siliconflow.cn/v1"
)
#chat-textarea
CHROME_EXE = r'C:\Users\g\AppData\Local\Google\Chrome\Application\chrome.exe'

# ====================== AI 分析页面（修复版） ======================
def show_all_selectors(soup):
    """
    返回页面所有可用选择器：
    返回格式：字典 → 包含 class、id、links、list_items、input_selectors
    """
    result = {
        "class_selectors": [],
        "id_selectors": [],
        "link_selectors": [],
        "visible_inputs": [],   # 可见输入框（不含#kw）
        "all_texts": [],
        "buttons": [],  # 按钮
        'textarea_selectors':[]
    }
    for tag in soup.find_all(True):
        txt = tag.get_text(strip=True)
        if txt and 1 < len(txt) < 100:
            if tag.get("id"):
                sel = f"#{tag['id']}"
            elif tag.get("class"):
                sel = f"{tag.name}.{'.'.join(tag.get('class'))}"
            else:
                sel = f'{tag.name}:has-text("{txt}")'
            result["all_texts"].append({"text": txt, "selector": sel})

    for tag in soup.find_all(["input", "textarea"]):
        if tag.get("type") == "hidden": continue
        if tag.has_attr("hidden"): continue
        if tag.get("id") == "kw": continue  # 百度隐藏搜索框直接跳过
        sel = None
        if tag.get("id"):
            sel = f"#{tag['id']}"
        elif tag.get("placeholder"):
            sel = f'{tag.name}[placeholder="{tag.get("placeholder")}"]'
        elif tag.get("class"):
            sel = f"{tag.name}.{'.'.join(tag.get('class'))}"

        if sel:
            result["visible_inputs"].append(sel)
    for btn in soup.find_all(["button", "input[type='submit']"]):
        txt = btn.get("value") or btn.get_text(strip=True)
        if txt and len(txt) < 20:
            result["buttons"].append(f'button:has-text("{txt}")')
    # 1. 所有 class
    classes = set()
    for tag in soup.find_all(True):
        if tag.get('class'):
            classes.add("." + ".".join(tag.get("class")))
    result["class_selectors"] = sorted(classes)

    # 2. 所有 id
    ids = set()
    for tag in soup.find_all(True):
        if tag.get('id'):
            ids.add("#" + tag.get("id"))
    result["id_selectors"] = sorted(ids)

    # 3. 所有可点击的 a 标签
    links = []
    for a in soup.find_all("a"):
        text = a.get_text(strip=True)
        if text and len(text) < 20:
            links.append(f'a:has-text("{text}")')
    result["link_selectors"] = links

    # 4. 所有列表 li
    list_items = []
    for li in soup.find_all("li"):
        cls = ".".join(li.get("class", []))
        if cls:
            list_items.append(f"li.{cls}")
    result["list_selectors"] = list_items

    # ==============================================
    # 【新增】5. 所有输入框 input 选择器（最实用版本）
    # ==============================================
    input_selectors = []
    for input_tag in soup.find_all("input"):
        # 按 placeholder
        placeholder = input_tag.get("placeholder")
        if placeholder:
            input_selectors.append(f'input[placeholder="{placeholder}"]')

        # 按 name
        name = input_tag.get("name")
        if name:
            input_selectors.append(f'input[name="{name}"]')

        # 按 id
        input_id = input_tag.get("id")
        if input_id:
            input_selectors.append(f"#{input_id}")

        # 按 class
        cls = input_tag.get("class")
        if cls:
            input_selectors.append(f".{'.'.join(cls)}")

    # 去重 + 保存
    result["input_selectors"] = list(set(input_selectors))
    # 新增：提取所有textarea文本域输入框
    textarea_selectors = []
    for textarea_tag in soup.find_all("textarea"):
        # placeholder选择器
        placeholder = textarea_tag.get("placeholder")
        if placeholder:
            textarea_selectors.append(f'textarea[placeholder="{placeholder}"]')
        # id选择器
        textarea_id = textarea_tag.get("id")
        if textarea_id:
            textarea_selectors.append(f"#{textarea_id}")
        # class选择器
        cls = textarea_tag.get("class")
        if cls:
            textarea_selectors.append(f'textarea.{".".join(cls)}')

    result["textarea_selectors"] = list(set(textarea_selectors))
    return result
def input_buttons(soup):
    # ==============================
    # 【核心】一次性获取所有 button + input + textarea
    # ==============================

    # 1. 获取所有按钮
    buttons = soup.find_all("button")

    # 2. 获取所有输入框 input
    inputs = soup.find_all("input")

    # 3. 获取所有文本域 textarea
    textareas = soup.find_all("textarea")

    # ==============================
    # 自动生成可直接使用的 Playwright 选择器
    # ==============================
    all_elements = []

    # 处理 button
    for btn in buttons:
        text = btn.get_text(strip=True)
        all_elements.append({
            "type": "button",
            "text": text,
            "selector": f'button:has-text("{text}")' if text else "button"
        })

    # 处理 input
    for inp in inputs:
        selector = None
        if inp.get("id"):
            selector = f"#{inp['id']}"
        elif inp.get("placeholder"):
            selector = f'input[placeholder="{inp["placeholder"]}"]'
        elif inp.get("name"):
            selector = f'input[name="{inp["name"]}"]'
        elif inp.get("class"):
            selector = f"input.{'.'.join(inp.get('class'))}"
        else:
            selector = "input"

        all_elements.append({
            "type": "input",
            "selector": selector
        })

    # 处理 textarea
    for ta in textareas:
        selector = None
        if ta.get("id"):
            selector = f"#{ta['id']}"
        elif ta.get("placeholder"):
            selector = f'textarea[placeholder="{ta["placeholder"]}"]'
        elif ta.get("class"):
            selector = f"textarea.{'.'.join(ta.get('class'))}"
        else:
            selector = "textarea"

        all_elements.append({
            "type": "textarea",
            "selector": selector
        })
    print(all_elements)
    return all_elements
def ai_analyze_page(task, url):
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"}
        response = requests.get(url, headers=headers)
        soup = BeautifulSoup(response.text, "html.parser")
        input_button = input_buttons(soup)
        selectors=show_all_selectors(soup)
        print("【生成选择器】", selectors)
        return (selectors,input_button)
    except Exception as e:
        print("AI分析出错，使用默认选择器：", e)
        return e

# ====================== AI 生成 STEPS（修复版，不会JSON报错） ======================
def agent_plan_steps(task, url):
    selectors, input_button = ai_analyze_page(task, url)

    system_prompt = """
    你是RPA步骤生成器，只返回标准JSON数组，不要任何多余文字、不要注释。
    规则：
    1. 只返回标准JSON数组，**绝对不能返回noaction、空action、null**
    2. 必须包含 action，支持：goto、click、wait、extract_list、screenshot、enter；如果使用输入框用fill.
    3.当有含有selector，输入框有textarea和input，选择器优先用textarea，用id_selectors的#chat-textarea来定位；其次用 input_selectors的name + type来定位
    4.使用输入框、按钮时，用id_selectors的#chat-textarea来定位；
    5.如果用户提供错误，措施，优化STEPS.
示例：
    [
        {{"action":"goto","url":"https://book.douban.com/tag/小说"}},
        {{"action":"wait","time":2}},
        {{"action":"extract_list","selector":".subject-item","fields":{{"书名":"h2 a","作者":".pub","评分":".rating_nums","简介":"p"}}}},
        {{"action":"screenshot","name":"finish"}}
    ]
   [
    {"action": "goto", "url": "https://www.baidu.com"},
    {"action": "screenshot"},
    {"action": "fill", "selector":'#chat-textarea', "text": "北京天气"},
    {"action": "screenshot"},
    {"action": "click", "selector": "#chat-submit-button"},
    {"action": "screenshot"},
    {"action": "wait", "time": 2},
    {"action": "screenshot"}
]
    """

    user_prompt = f"根据{task}拆分多个action，选择器：{selectors}，输入框与按钮：{input_button},有action中需要选择器的就从{selectors}选走出来，如果有输入框与按钮就根据输入框与按钮：{input_button}和选择器{input_button}挑选选择器，生成标准STEPS"

    try:
        response = client.chat.completions.create(
            model="deepseek-ai/DeepSeek-V3.2",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1
        )

        steps_json = response.choices[0].message.content.strip()
        steps = json.loads(steps_json)
        print("\n✅ AI生成STEPS：")
        print(json.dumps(steps, ensure_ascii=False, indent=2))
        return steps

    except Exception as e:
        print("⚠️ AI生成失败，使用固定标准STEPS")
        return [
            {"action": "goto", "url": "https://book.douban.com/tag/小说"},
            {"action": "wait", "time": 2},
            {
                "action": "extract_list",
                "selector": ".subject-item",
                "fields": {
                    "书名": "h2 a",
                    "作者出版社": ".pub",
                    "评分": ".rating_nums",
                    "简介": "p"
                }
            },
            {"action": "screenshot", "name": "finish"}
        ]

# ====================== 执行 STEPS ======================
def run_record(STEPS):
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_EXE,
            headless=False,
            args=["--start-maximized"]
        )
        context = browser.new_context(viewport={"width":1920,"height":1080})
        page = context.new_page()

        for i, step in enumerate(STEPS):
            print(f"执行步骤 {i+1}:", step)

            try:
                if step["action"] == "goto":
                    page.goto(step["url"])
                    page.wait_for_load_state("networkidle")

                elif step["action"] == "fill":
                    page.wait_for_selector(step["selector"], state="visible", timeout=10000)
                    page.click(step["selector"])
                    page.fill(step["selector"], step["text"])
                elif step["action"] == "click":
                    page.wait_for_selector(step["selector"], state="visible", timeout=10000)
                    page.click(step["selector"], timeout=5000, force=True)
                    page.wait_for_load_state("networkidle")

                elif step["action"] == "wait":
                    import time
                    time.sleep(step["time"])

                elif step["action"] == "enter":
                    page.locator(step["selector"]).press("Enter")
                elif step["action"] == "screenshot":
                    page.screenshot(path=f"record-step-{i+1}.png")

                elif step["action"] == "extract_list":
                    items = page.query_selector_all(step["selector"])
                    result = []
                    for item in items:
                        book = {}
                        for field_name, field_selector in step["fields"].items():
                            ele = item.query_selector(field_selector)
                            book[field_name] = ele.inner_text().strip() if ele else ""
                        result.append(book)
                    print("\n📊 采集结果：")
                    for r in result:
                        print(r)
                    print(f"\n✅ 采集完成，共 {len(result)} 本图书")

            except Exception as e:
                print(f"❌ 步骤 {i+1} 出错：{e}")
                browser.close()
                return

        browser.close()
        print("✅ 录制完成")

# ====================== 生成脚本 ======================
def generate_script(STEPS):
    os.makedirs("rpa", exist_ok=True)
    code = '''from playwright.sync_api import sync_playwright
import time

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={"width":1920,"height":1080})
        page = context.new_page()
'''

    for i, step in enumerate(STEPS):
        if step["action"] == "goto":
            code += f'\n        page.goto("{step["url"]}")'
            code += '\n        page.wait_for_load_state("networkidle")'

        elif step["action"] == "click":
            code += f'\n        page.click("{step["selector"]}", force=True)'
            code += '\n        page.wait_for_load_state("networkidle")'

        elif step["action"] == "fill":
            code += f'\n        page.fill("{step["selector"]}", "{step["text"]}")'

        elif step["action"] == "wait":
            code += f'\n        time.sleep({step["time"]})'

        elif step["action"] == "screenshot":
            code += f'\n        page.screenshot(path="record-step-{i + 1}.png")'

        elif step["action"] == "enter":
            code += f'\n        page.locator("{step["selector"]}").press("Enter")'

        elif step["action"] == "extract_list":
            code += f'''
            # 列表数据提取
            items = page.query_selector_all("{step["selector"]}")
            results = []
            for item in items:
                data = {{}}
    '''
            for field, sel in step["fields"].items():
                code += f'''
                data["{field}"] = item.query_selector("{sel}").inner_text().strip() if item.query_selector("{sel}") else ""
    '''
            code += '''
                results.append(data)
            print("提取结果：", results)
    '''
    code += """
        browser.close()
        print("✅ RPA 执行完成")

if __name__ == "__main__":
    run()
"""
    with open(f"rpa/task.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("✅ 脚本已生成：rpa/task.py")

# ====================== 主程序 ======================
if __name__ == "__main__":
    print("▶️ 开始运行 AI 自动化爬虫...\n")
    STEPS = agent_plan_steps(task, url)
    run_record(STEPS)
    generate_script(STEPS)
    print("\n🎉 全部完成！")
