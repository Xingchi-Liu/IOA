import json
from .searching import create_searcher
from .fetching import Fetcher
from .extracting import Extractor
from .filtering import ReferenceFilter
import time
import logging

from typing import Optional, Union, List, Dict, Tuple, Iterable, Callable, Any

class ReferenceRetiever():
    def __init__(self, embedding_model, device=None, filter_max_batch_size=400, searcher="serpapi") -> None:
        self.searcher = create_searcher(searcher)
        self.fetcher = Fetcher()
        self.extractor = Extractor()
        self.filter = ReferenceFilter(embedding_model, device, filter_max_batch_size)

    def query(self, question) -> List[Dict[str, str]]:
        tim0 = time.time()
        logging.debug("[System] Searching ...")
        # print("[System] Searching ...")
        search_results = self.searcher.search(question)
        urls = [result.url for result in search_results]
        titles = {result.url: result.title for result in search_results}
        logging.debug(f"[System] Count of available urls: {len(urls)}")
        if len(urls) == 0:
            logging.debug("[System] No available urls. Please check your network connection.")
            return None
        
        time1 = time.time()
        logging.debug(f"[System] Searching time: {time1-tim0}")

        logging.debug("[System] Fetching ...")
        fetch_results = self.fetcher.fetch(urls)
        cnt = sum([len(fetch_results[key]) for key in fetch_results])
        #如果没有搜索到内容，就重复fetch，最大次数为5次
        fetch_count = 0
        while cnt == 0 and fetch_count < 5:
            fetch_results = self.fetcher.fetch(urls)
            cnt = sum([len(fetch_results[key]) for key in fetch_results])
            fetch_count += 1

        logging.debug(f"[System] Count of available fetch results: {cnt}")
        if cnt == 0:
            logging.debug("[System] No available fetch results. Please check playwright or your network.")
            return None
            
        time2 = time.time()
        logging.debug(f"[System] Fetching time: {time2-time1}")

        logging.debug("[System] Extracting ...")
        data_list = []
        for url in fetch_results:
            extract_results = self.extractor.extract_by_html2text(fetch_results[url])
            for value in extract_results:
                data_list.append({
                    "url": url,
                    "title": titles[url],
                    "text": value
                })
        logging.debug(f"[System] Count of paragraphs: {len(data_list)}")
        if len(data_list) == 0:
            logging.debug("[System] No available paragraphs. The references provide no useful information.")
            return None
        
        time3 = time.time()
        logging.debug(f"[System] Extracting time: {time3-time2}")
        
        logging.debug("[System] Filtering ...")
        return self.filter.produce_references(question, data_list, 5)