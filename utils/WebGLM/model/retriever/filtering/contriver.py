import torch
from transformers import AutoTokenizer, AutoModel
from sentence_transformers import SentenceTransformer
import os
import time
import logging

from typing import Optional, Union, List, Dict, Tuple, Iterable, Callable, Any

class ContrieverScorer:
    def __init__(self, embedding_model, device=None, max_batch_size=400) -> None:
        self.retriever_model = embedding_model
        # self.device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu") if not device else device
        self.device = "cpu"

        # self.query_encoder = self.query_encoder.to(self.device).eval()  #.eval() to freeze the model
        # self.reference_encoder = self.reference_encoder.to(self.device).eval()
        assert max_batch_size > 0
        self.max_batch_size = max_batch_size

    def get_query_embeddings(self, sentences: List[str]) -> torch.Tensor:
        # Tokenization and Inference
        torch.cuda.empty_cache()
        with torch.no_grad():
            inputs = self.tokenizer(sentences, padding=True,
                                    truncation=True, return_tensors='pt')
            #print("inputs: ", inputs)  #{'input_ids': tensor([[ 101, 7592, 1010, 2040, 2024, 2017, 1029,  102]]), 'token_type_ids': tensor([[0, 0, 0, 0, 0, 0, 0, 0]]), 'attention_mask': tensor([[1, 1, 1, 1, 1, 1, 1, 1]])}
            for key in inputs:
                inputs[key] = inputs[key].to(self.device)
            outputs = self.query_encoder(**inputs)
            #print("outputs", outputs.shape)
            # Mean Pool
            token_embeddings = outputs[0]
            mask = inputs["attention_mask"]
            token_embeddings = token_embeddings.masked_fill(
                ~mask[..., None].bool(), 0.)
            sentence_embeddings = token_embeddings.sum(
                dim=1) / mask.sum(dim=1)[..., None]
            #print("sentence_embeddings: ", sentence_embeddings.shape)  #生成二维张量,sentence_embeddings:  torch.Size([1, 768])
            return sentence_embeddings
    
    # def get_embeddings(self, sentences: List[str]) -> torch.Tensor:
    #     # Tokenization and Inference
    #     torch.cuda.empty_cache()
    #     with torch.no_grad():
    #         inputs = self.tokenizer(sentences, padding=True,
    #                                 truncation=True, return_tensors='pt')
    #         for key in inputs:
    #             inputs[key] = inputs[key].to(self.device)
    #         outputs = self.reference_encoder(**inputs)
    #         # Mean Pool
    #         token_embeddings = outputs[0]
    #         mask = inputs["attention_mask"]
    #         token_embeddings = token_embeddings.masked_fill(
    #             ~mask[..., None].bool(), 0.)
    #         sentence_embeddings = token_embeddings.sum(
    #             dim=1) / mask.sum(dim=1)[..., None]
    #         return sentence_embeddings

    def get_embeddings_wtr(self, sentences: List[str]) -> torch.Tensor:
        torch.cuda.empty_cache()
        with torch.no_grad():
            # print(self.retriever_model)
            # embeddings = self.retriever_model.encode(sentences, normalize_embeddings=True)
            #使用m3e 远程访问链接
            embeddings = self.retriever_model.encode(sentences)
            return torch.tensor(embeddings).to(self.device)

    def score_documents_on_query(self, query: str, documents: List[str]) -> torch.Tensor:
        # query_embedding = self.get_query_embeddings([query])[0]
        # document_embeddings = self.get_embeddings(documents)
        query_embedding = self.get_embeddings_wtr([query])
        document_embeddings = self.get_embeddings_wtr(documents)
        similarity_scores = query_embedding@document_embeddings.T
        return similarity_scores.squeeze()    #这里格外注意不能这么写：query_embedding@document_embeddings.T.squeeze()

    def select_topk(self, query: str, documents: List[str], k=1):
        """
        Returns:
            `ret`: `torch.return_types.topk`, use `ret.values` or `ret.indices` to get value or index tensor
        """
        scores = []
        logging.info(f"documents: {len(documents)}")
        #防止documents过长，进行截断，取前200个
        if len(documents) > 200:
            documents = documents[:200]
            logging.info(f"clipped documents: {len(documents)}")
        for i in range((len(documents) + self.max_batch_size - 1) // self.max_batch_size):
            scores.append(self.score_documents_on_query(query, documents[self.max_batch_size*i:self.max_batch_size*(i+1)]).to('cpu'))
            # print(scores[i].shape)
        print("scores: ",scores)
        scores = torch.concat(scores)
        print(len(scores))
       
        return scores.topk(min(k, len(scores)))


class ReferenceFilter:
    def __init__(self, embedding_model, device=None, max_batch_size=400) -> None:
        self.scorer = ContrieverScorer(embedding_model, device, max_batch_size)

    def produce_references(self, query, paragraphs: List[Dict[str, str]], topk=5) -> List[Dict[str, str]]:
        """Individually calculate scores of each sentence, and return `topk`. paragraphs should be like a list of {title, url, text}."""
        # paragraphs = self._pre_filter(paragraphs)

        time0 = time.time()

        texts = [item['text'] for item in paragraphs]
        topk = self.scorer.select_topk(query, texts, topk)
        indices = list(topk.indices.detach().cpu().numpy())

        print(f"Filtering time: {time.time() - time0}")

        return [paragraphs[idx] for idx in indices]


