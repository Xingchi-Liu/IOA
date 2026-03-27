import asyncio
from playwright.async_api import async_playwright, Page
 

results ={}
status ={}
context = None
        

async def one_page_handle(context, url):
    # 开启事件监听
    # page.on('response',printdata)
    # 进入子页面
    try:
        global results
        results[url] = [None,None]
        response = await context.request.get(url, timeout=5000)
        # 等待子页面加载完毕
        results[url] = (response.status, await response.text())
    except Exception as e:
        pass

# async def one_page_handle(context, url, max_retries=3):
#     retry_count = 0
#     while retry_count < max_retries:
#         try:
#             page = await context.new_page()
#             await page.goto(url, timeout=50000)  # 增加等待时间
#             status = await page.evaluate("() => document.readyState")  # 检查页面加载状态
#             if status == "complete":
#                 results[url] = (200, await page.content())
#                 await page.close()
#                 return
#             else:
#                 await page.close()
#         except Exception as e:
#             retry_count += 1
#             print(f"Error fetching {url}, retry {retry_count}/{max_retries}: {e}")
#             await asyncio.sleep(1)  # 等待一段时间再重试
#     # 如果重试次数达到最大限制，则记录失败
#     results[url] = (None, None)
#     print(f"Failed to fetch {url} after {max_retries} attempts")
 
async def get_conetent():
    global context
    if not context:
        # print("加载驱动")
        playwright = await async_playwright().start()
        browser = await playwright.firefox.launch()
        # 新建上下文
        context = await browser.new_context()
    return context
    

async def close_browser(browser):
     # 关闭浏览器驱动
    await browser.close()

async def get_raw_pages_(context, urls):
    # 封装异步任务
    tasks = []
    global results
    results = {}
    for url in urls:
        tasks.append(asyncio.create_task(one_page_handle(context, url)))
 
    await asyncio.wait(tasks, timeout=10)

   
#async def get_raw_pages(urls, close_browser=False):
#    context = await get_conetent()
#    await get_raw_pages_(context,urls)

async def get_raw_pages(urls):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context()
        tasks = [asyncio.create_task(one_page_handle(context, url)) for url in urls]
        await asyncio.gather(*tasks)
        await browser.close()
    
