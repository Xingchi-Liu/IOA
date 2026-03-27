import os
import sys
import importlib
import logging

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.append(project_root)


def load_tools():
    tools = {}
    tool_dir = os.path.dirname(__file__)

    skip_files = ['tool_base.py', 'loader.py', '__init__.py', 'test.py']
    for file in os.listdir(tool_dir):
        if file.endswith('.py') and file not in skip_files:
            module_name = f'{file[:-3]}'
            try:
                module = module = importlib.import_module(f'tool.{module_name}')
                logging.debug(f"成功导入模块： {module_name}")
                for attr in dir(module):
                    tool_class = getattr(module, attr)

                    if isinstance(tool_class, type):
                        try:
                            tool_instance = tool_class(None)
                            if hasattr(tool_instance, 'toolcode'):
                                tools[tool_instance.toolcode] = tool_instance
                                logging.debug(f"从模块：{module_name}.{attr}成功注册工具： {tool_instance.toolcode}")
                        except Exception as e:
                            logging.error(f"注册工具出错： {module_name}.{attr}: {e}", exc_info=True)
            except Exception as e:
                logging.error(f"导入模块错误： {module_name}: {e}", exc_info=True)
    return tools

TOOLS = load_tools()


if __name__ == "__main__":
    print("加载的工具：")
    for tool_code, tool_instance in TOOLS.items():
        if hasattr(tool_instance, 'intention'):
            print(f"工具 {tool_code} 的 intention: {tool_instance.intention}")
        else:
            print(f"工具 {tool_code} 缺少 intention 属性")
