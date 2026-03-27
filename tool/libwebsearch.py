from .tool_base import toolbase  # 假设 toolbase 是正确的工具基类
import Agently  # 假设 Agently 是正确的引擎模块
from config.config import agent_factory, milvus_uri, milvus_user, milvus_password, COLLECTION_NAME, embedding_model_path
from services.history import HISTORY_CHAR_LIMIT
import sys
import requests
import json


utils_path = '/home/shanghaiyuan/IOAAgent/utils'  # 替换为utils包的实际路径
if utils_path not in sys.path:
    sys.path.append(utils_path)

from WebGLM.model import load_model, citation_correction
from WebGLM.arguments import add_model_config_args
from sentence_transformers import SentenceTransformer
import argparse
from time import time
from pymilvus import MilvusClient
import logging

class Embedding_model:
    def __init__(self, model=None, url=None):
        self.model=model
        self.url=url

    def encode(self, query=None):
        headers = {'Content-Type': 'application/json'}
        embeddings = []
        for q in query:
            data = {
                "model": self.model,
                "prompt": q
            }
            try:
                response = requests.post(self.url, data=json.dumps(data), headers=headers)
                response.raise_for_status()  # 将抛出HTTP错误
                embedding = response.json()  # 返回JSON解析后的数据
                embedding = embedding['embedding']
                # print("------------------")
            except requests.exceptions.HTTPError as errh:
                print(f"Http Error: {errh}")
            except requests.exceptions.ConnectionError as errc:
                print(f"Error Connecting: {errc}")
            except requests.exceptions.Timeout as errt:
                print(f"Timeout Error: {errt}")
            except requests.exceptions.RequestException as err:
                print(f"OOps: Something Else: {err}")

            embeddings.append(embedding)
        return embeddings

class LibWebSearch(toolbase):
    def __init__(self, agent=None):
        super().__init__(agent)
        self.description = "获取回答问题所需的知识"
        self.intention = "获取外部知识" #参考信息
        self.toolcode = "ai.assistant.knowledgeRetrieval"
        self.source = "网页检索"
        #知识库检索和外部检索应该不需要参数补全，只需要一个query即可
        self.top_k = 3
        # self.embedding_model = SentenceTransformer(embedding_model_path)
        self.embedding_model = Embedding_model(model="chevalblanc/acge_text_embedding", url=embedding_model_path)

        self.COLLECTION_NAME = COLLECTION_NAME

        self.client = MilvusClient(
            uri=milvus_uri,
            user=milvus_user,
            password=milvus_password
        )

    def run(self, history, chat_request):
        super().run(history, chat_request)
        workflow = Agently.Workflow()
        top_k = self.top_k
        embedding_model = self.embedding_model
        COLLECTION_NAME = self.COLLECTION_NAME
        client = self.client 
        tool_agent = agent_factory.create_agent()
        # print("history:",history)
        logging.debug(f"history: {history}")
        query = history[-1]['user_input']
        project_id = chat_request.project_id

        source = "本地知识库"

        @workflow.chunk()
        def retrieve_from_lib(self, storage):    #向量检索
            query_vectors = embedding_model.encode([query])
            partition_name = "_" + str(project_id)

            #检查项目分区是否存在
            partition_list = client.list_partitions(collection_name=COLLECTION_NAME)
            # 打印该集合的所有分区名称
            logging.debug(f"集合 {COLLECTION_NAME} 中的所有分区:{partition_list}；查询的分区名称为{partition_name}")
            retrieve_result = ""
            if partition_name not in partition_list:
                storage.set("ref", "")
            else:
                try:
                    res = client.search(
                        collection_name=COLLECTION_NAME,     # target collection
                        partition_names=[partition_name],                  # target partition
                        data=query_vectors,                # query vectors
                        limit=top_k,                           # number of returned entities
                        output_fields=["content", "content_id", "file_name", "file_id", "project_id"]
                    )
                except Exception as e:
                    print("Error: " + str(e))
                    return str(e), 500
                # print("res:", res)
                logging.debug(f"milvus_res: {res}")
                res1 = [item['entity']['content'] for sublist in res for item in sublist]
                res1 = [item.replace(":", "\n", 1) for item in res1]
                res1 = ["### "+item for item in res1]
                res1 = [item.replace("/", "\n####", 1) for item in res1]
                res1 = [item.replace("/", "\n#####", 1) for item in res1]

                res2 = [item['distance'] for sublist in res for item in sublist]

                # retrieve_result = '\n'.join(res1)
                retrieve_result = res1
                retrieve_disance = res2
                storage.set("lib_distance", retrieve_disance)
                storage.set("ref", retrieve_result)
            storage.set("source", "本地知识库")
            # self.source = "本地知识库"
            source = "本地知识库"

            return retrieve_result
        
        @workflow.chunk()
        def decide_if_websearch(self, storage):  #判断检索出来的内容是否已经足够作为参考信息
            lib_ref = storage.get("ref")
            lib_distance = storage.get("lib_distance")
            logging.debug(f"lib_distance: {lib_distance}")
            logging.debug(f"lib_ref: {lib_ref}")

            if lib_ref == "":
                if_search = 0
                logging.debug("直接web search")
                return if_search
            else:
                sorted_indices = sorted(range(len(lib_distance)), key=lambda i: lib_distance[i], reverse=False)
                index1, index2, index3 = sorted_indices[0], sorted_indices[1], sorted_indices[2]
                # if lib_distance[index1] < 105:           #存在相关度很高的信息，直接返回（m3e)
                if lib_distance[index1] < 160:           #存在相关度很高的信息，直接返回(acge)
                    storage.set("lib_or_llm", 0)
                    if_search = 1
                    smaller_indices = [i for i in range(len(lib_distance)) if lib_distance[i] < 155]
                    logging.debug(f"smaller_indices: {smaller_indices} and distances: {[lib_distance[i] for i in smaller_indices]}")
                    direct_lib_ref = [lib_ref[j] for j in smaller_indices]
                    retrieve_ref = '\n'.join(direct_lib_ref)
                else:                                   #没有相关度很高的信息，处理之后返回
                    lib_distance_avg = sum(lib_distance)/len(lib_distance)
                    logging.debug(f"lib_distance_avg: {lib_distance_avg}")

                    if_search = 0
                    storage.set("lib_or_llm", 1)
                    retrieve_ref = ""
                    
                    # if lib_distance_avg > 150:   #(m3e)
                    if lib_distance_avg > 350:    #直接web search
                        storage.set("lib_or_llm", 1)
                        if_search = 0
                    else:                                      #让LLM判断参考信息是直接输出还是整理之后输出
                        retrieve_ref = '\n'.join(lib_ref)
                        logging.debug(f"检索信息的长度: {len(retrieve_ref)}")
                        if len(retrieve_ref) > HISTORY_CHAR_LIMIT:  #先判断lib_ref的三条信息的长度之和是否超过8000
                            #获取lib_distance第一第二小的两个索引，然后找到对应的lib_ref的内容
                            retrieve_ref = lib_ref[index1] + "\n" + lib_ref[index2]
                            prompt = f'现在有一个问题:{query}\n以及它的参考信息:\n{retrieve_ref}\n请判断\
                                    参考信息是否已经足够回答问题，如果参考信息可直接作为答案输出，请回答 YES；如果还需要整理，请回答 NO。\
                                    输出只包含一个单词YES或者NO，不要包含其他内容。'
                            output = tool_agent.input("").instruct(prompt).start()
                            logging.debug(f"YES/NO 判断结果: {output}")
                            logging.debug(f"{output}")
                            if output == "YES":
                                storage.set("lib_or_llm", 0)
                                if_search = 1
                            else:
                                storage.set("lib_or_llm", 1)
                                if_search = 1
                        else:                                       #不超过8000，则拼接后让LLM输出
                            storage.set("lib_or_llm", 1)
                            if_search = 1
                storage.set("ref", retrieve_ref)      
                    
                # if 110 < lib_distance_avg < 150:
                #     storage.set("lib_or_llm", 1)
                #     if_search = 1
                # elif lib_distance_avg <= 110:
                #     storage.set("lib_or_llm", 0)      #直接返回参考信息
                #     if_search = 1
                # else:
                #     storage.set("lib_or_llm", 1)
                #     if_search = 0
                
                # prompt = f'现在有一个问题:{query}\n以及它的参考信息:\n{lib_ref}\n请判断\
                # # 参考信息是否足够回答问题，如果足够，请回答1；否则回答0。'

                # outputs = tool_agent.input(history).instruct(prompt).start()
                # logging.debug(f"output: {outputs}")

                # if outputs == "0" or outputs == "1":
                #     llm_if_search = int(outputs)
                # else:        #没有按照规则输出，则忽略
                #     llm_if_search = 0    

                # if lib_if_search == 1:
                #     if_search = 1
                # elif llm_if_search == 1:
                #     if_search = 1
                # else:
                #     if_search = 0
                lib_or_llm = storage.get("lib_or_llm")
                logging.debug(f"lib_or_llm: {lib_or_llm}")
                logging.debug(f"if_search: {if_search}")

                return if_search
            
        @workflow.chunk()
        def retrieve_from_web(self, storage):
            arg = argparse.ArgumentParser()
            add_model_config_args(arg)
            args = arg.parse_args()
            webglm = load_model(embedding_model, args)
            question = query
            start_time = time()  #测试时间
            question = question.strip()
            final_results = {}
            output = webglm.stream_query(question)
            logging.debug(f"info from web search: {output}")

            print("Time taken: %.2f seconds"%(time() - start_time))
            references = [ref['text'] for ref in output]
            references = '\n'.join(references)
            storage.set("ref", references)
            storage.set("source", "网页检索")
            # self.source = "网页检索"
            source = "网页检索"

            return references

        @workflow.chunk()
        def conclude(self, storage):
            # prompt1 = f'现在有一个问题:{query}\n以及来自{storage.get("source")}的参考信息:\n{storage.get("ref")}\n请根据参考信息回答该问题。要求输出是markdown格式。'
            lib_or_llm = storage.get("lib_or_llm")
            if lib_or_llm == 0:      #直接返回参考信息
                # prompt = "根据参考信息，结果如下：\n"
                reference = storage.get("ref")
                original_output = f"根据参考信息，结果如下：\n{reference}"
                output = original_output.replace('*', '').replace('\\', '')

                logging.debug("最终输出：")
                logging.debug(output)
                return output
            else:
                prompt = f'现在有一个问题:{query}\n以及来自{storage.get("source")}的参考信息:\n{storage.get("ref")}。请根据参考信息以及历史信息回答该问题。要求输出是markdown格式，不要输出```。'
                # history_copy = history[-2:]

                output = tool_agent.input(history).instruct(prompt).start()      #省去history参数
                # analysis_result = tool_agent.input(formatted_data).instruct(prompt).output({"分析结果": ""}).start()        
                logging.debug("最终输出：")
                logging.debug(output)
                return output

        (
            workflow
                .connect_to("retrieve_from_lib")
                .connect_to("decide_if_websearch")
                .if_condition(lambda return_value, storage: int(return_value) > 0)
                    .connect_to("conclude")
                .else_condition()
                    .connect_to("retrieve_from_web")
                    .connect_to("conclude")
        )

        workflow.chunks["conclude"].connect_to("END")
        result = workflow.start()
        print("tool输出为：", result.get('default'))
        self.source = source
        return result.get('default')
