from .retriever import ReferenceRetiever
# from transformers import AutoTokenizer, AutoModel
import re, os
import time
# import chatglm_cpp

class WebGLM:
    def __init__(self, embedding_model, device=None, filter_max_batch_size=400, searcher_name="serpapi") -> None:
        self.device = device
        self.ref_retriever = ReferenceRetiever(embedding_model, device, filter_max_batch_size, searcher_name)
        # self.tokenizer = AutoTokenizer.from_pretrained(webglm_ckpt_path, trust_remote_code=True)
        # self.model = AutoModel.from_pretrained(webglm_ckpt_path, trust_remote_code=True, device='cuda')

        # if device:
        #     self.model.to(device)
        # self.model.eval()    

    def stream_query(self, question):
        refs = self.ref_retriever.query(question)
        if not refs:
            return None
        return refs

def load_model(embedding_model, args):
    # webglm_ckpt_path = args.webglm_ckpt_path 
    embedding_model = embedding_model
    # if not retiever_ckpt_path:
    #     print('Retriever checkpoint not specified, please specify it with --retriever_ckpt_path or $WEBGLM_RETRIEVER_CKPT')
    #     exit(1)
    if args.serpapi_key:
        os.environ["SERPAPI_KEY"] = args.serpapi_key
    
    print('WebGLM Initializing...')
    
    webglm = WebGLM(embedding_model, args.device, args.filter_max_batch_size, args.searcher)
    
    print('WebGLM Loaded')
    
    return webglm