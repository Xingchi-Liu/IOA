from neo4j import GraphDatabase
import json
import re
import Agently
from difflib import get_close_matches
from config.config import neo4j_uri, neo4j_user, neo4j_password, agent_factory
import logging

#f'请仔细查看以下所有的房间名称，优先选择其中包含"{space}"的房间名称，只回答选择的名称,不要有其他额外的文字。如果没有包含"{space}"的房间名称，选择一个与"{space}"名称最接近的项,只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{unique_space_names}'
def query_devices_pmsid(data, tool_agent):
    """ 
    查询target_device的pmsid，根据楼层和房间信息进行筛选
    Args:
        data (dict): 包含项目名称、楼层数、房间号、设备名称信息
    Return:
        result_list (list): 包含pmsid和是否需要信息补全的列表.第一个元素为PMSId(如果只有一个设备为str,如果有多个设备为list),第二个元素为是否需要信息补全的Yes/No,Yes表示需要信息补全,No表示不需要信息补全。
        1、如果没有房间信息,返回空值和Yes,需要信息补全
        2、中间节点(楼层或者房间)查询不到,返回空值和No,不需要信息补全，重新输入
        3、设备查询不到,返回空值和No,不需要信息补全, 重新输入
        4、设备查询一个,返回PMSId和No,不需要信息补全, 确认正确
        5、设备查询多个,返回PMSId列表和判断是否需要信息补全, 返回PMSId列表和Yes(信息缺失需要信息补全,返回所有设备需要用户确认)或者PMSId列表和No(没有信息缺失，返回所有设备可能查找多个设备）
    
    """
    project_id = data.get("项目名称")
    storey = data.get("楼层数")
    space = data.get("房间号(名)")
    device = data.get("设备名称")

    print("project_id", project_id)
    print("storey", storey)
    print("space", space)
    print("device", device)
    
    logging.info(f"storey数据类型{type(storey)}, space数据类型{type(space)}, device数据类型{type(device)}")

    if storey.lower() == 'null' or storey.lower() == 'none' or storey == {}:
        storey = None
    if space.lower() == 'null' or space.lower() == 'none' or space == {}:
        space = None


    uri = neo4j_uri
    driver = GraphDatabase.driver(uri, auth=(neo4j_user, neo4j_password))

    def run_query(driver, query, params=None):
        with driver.session() as session:
            result = session.run(query, params)
            return result.data()
    
    
    #如果没有房间信息，返回空值和需要信息补全
    if not space:
        result_list = ["", "Yes"]
        return result_list
    

    if storey and space:
        # 查询楼层节点
        storey_query = f"MATCH (s:Storey {{ProjectId:'{project_id}'}}) RETURN s.Name"
        storey_data = run_query(driver, storey_query)
        storey_names = [item['s.Name'] for item in storey_data]
        selected_storey = tool_agent.input(storey_names).instruct(
            f'请仔细查看以下所有楼层名称，选择一个与 {storey} 名称最接近的项,只回复选择的名称，如果没有找到，回复"none"即可。不要有其他额外的文字：{storey_names}').start()
        print("slected_storey", selected_storey)
        if  selected_storey.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{storey}' 的楼层信息，请检查楼层信息。")
            return result_list

        # 查询房间节点
        space_query = f"MATCH (s:Storey {{Name:'{selected_storey}', ProjectId:'{project_id}'}})-[]->(r:Space) RETURN r"
        space_data = run_query(driver, space_query)
        space_nodes = [item['r'] for item in space_data]
        unique_space_names = list(set([node['Name'] for node in space_nodes]))  # 去重房间名称
        selected_space = tool_agent.input(unique_space_names).instruct(
            f'请仔细查看以下所有的房间名称，优先选择其中包含"{space}"的房间名称，只回答选择的名称,不要有其他额外的文字。如果没有包含"{space}"的房间名称，选择一个与"{space}"名称最接近的项(例如:101房间对应101),只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{unique_space_names}').start()
        # selected_space = get_close_matches(space, unique_space_names, n=1)[0] # 找到最接近的房间名称
        print("selected_space", selected_space)
        selected_space_nodes = [node for node in space_nodes if node['Name'] in selected_space]
        if selected_space.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{space}' 对应的房间信息，请检查房间信息。")
            return result_list
        
    elif space:
        # 查询房间节点
        space_query = f"MATCH (s:Space {{ProjectId:'{project_id}'}}) RETURN s"
        space_data = run_query(driver, space_query)
        space_nodes = [item['s'] for item in space_data]
        unique_space_names = list(set([node['Name'] for node in space_nodes]))  # 去重房间名称
        selected_space = tool_agent.input(unique_space_names).instruct(
            f'请仔细查看以下所有的房间名称，优先选择其中包含"{space}"的房间名称，只回答选择的名称,不要有其他额外的文字。如果没有包含"{space}"的房间名称，选择一个与"{space}"名称最接近的项(例如:101房间对应101),只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{unique_space_names}').start()
        # selected_space = get_close_matches(space, unique_space_names, n=1)[0] # 找到最接近的房间名称
        print("selected_space", selected_space)
        selected_space_nodes = [node for node in space_nodes if node['Name'] in selected_space]
        if selected_space.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{space}' 对应的房间信息，请检查房间信息。")
            return result_list
    
    # 查询设备节点
    device_nodes = []
    for space_node in selected_space_nodes:
        device_query = f"""
            MATCH p=shortestPath((s:Space {{ProjectId: $project_id, Name: $space_name}})-[*..10]-(d))
            WHERE NONE(n IN nodes(p) WHERE 'Storey' IN labels(n))
              AND NONE(n IN nodes(p)[1..-1] WHERE 'Space' IN labels(n))
              AND d.ProjectId = $project_id
              AND ANY(label IN labels(d) WHERE label IN ['DistributionControlElement', 'EnergyConversionDevice', 'FlowController', 'FlowMovingDevice', 'FlowTerminal', 'Proxy'])
            RETURN DISTINCT d
        """
    device_result = run_query(driver, device_query, {'project_id': space_node['ProjectId'], 'space_name': space_node['Name']})
    device_nodes.extend([dict(node['d']) for node in device_result])
    # 根据名称去重
    unique_device_names = list(set([node['Name'] for node in device_nodes]))
    print(f"去重后得到 {len(unique_device_names)} 个不同名称的设备节点。")
    print("unique_device_names", unique_device_names)

    # 分批次让 agent 进行选择
    selected_device_names = []
    batch_size = 15  # 每批次提供给 agent 的设备节点数量
    batches = [unique_device_names[i:i + batch_size] for i in range(0, len(unique_device_names), batch_size)]
    for i, batch_names in enumerate(batches, start=1):
        prompt = f'请仔细查看以下所有的设备节点名称,优先选择其中包含 "{device}" 的设备名称(可以选择多个)。只回答选择的名称,不要有其他额外的文字。如果没有包含 "{device}" 的设备名称,请选择与 "{device}" 名称最接近的设备名称（可以选择多个）,只回答选择的名称,不要有其他额外的文字。如果没有接近的名称,请回复 "None":{batch_names}'
        batch_selected_names = tool_agent.input(batch_names).instruct(prompt).start()
        print(f"Batch {i} selected_device_names:", batch_selected_names)
        if batch_selected_names.strip() and batch_selected_names.strip() != "None":
            batch_selected_names = [name.strip().strip("'").strip('"') for name in batch_selected_names.split(',')]
            selected_device_names.extend(batch_selected_names)

    print("selected_device_names", selected_device_names)
    # 在设备节点列表中找到名称匹配的节点
    selected_device_nodes = [node for node in device_nodes if node['Name'] in selected_device_names]
    result_list = ["", "No"]
    if not selected_device_nodes:
        print("未找到名称为 '{device}' 对应的设备信息，请检查设备信息。")
        return result_list
    
    elif len(selected_device_nodes) == 1:
        print("找到唯一的设备节点。")
        try:
            result_list[0] = selected_device_nodes[0]['PMSId']
        except KeyError as e:
            print(f"设备节点 {selected_device_nodes[0]} 中没有 PMSId 属性。")
            result_list[0] = f"已经找到设备节点{selected_device_nodes[0]['Name']}，但设备节点没有PMSID属性"
        return result_list
    
    else:
        indicator = tool_agent.input(data).instruct(f'检查上述json块中是否还有值未None的元素，如果有请输出Yes，没有则输出No。注意你只能输出Yes或No，不要输出其他额外解释。').start()
        print("indicator", indicator)
        if indicator.strip().lower() == 'yes':
            filtered_devices = [node.get('PMSId') for node in selected_device_nodes if node['Name'] in selected_device_names]
            result_list[0] = filtered_devices
            result_list[1] = "Yes"
        else:
            result_list[1] = "No"        
    return result_list


def query_devices_path(data, tool_agent):
    """
    根据用户的历史对话，查询设备的路径，包含信息抽取任务和查询任务。
    Args:
        data (dict): 包含项目名称、楼层数、房间号、设备名称信息
        tool_agent (Agent): 信息抽取工具
    Return:
        result_list (list): 
        1、如果没有房间信息,返回空值和Yes,需要信息补全
        2、中间节点(楼层或者房间)查询不到,返回空值和No,不需要信息补全，重新输入
        3、设备查询不到,返回空值和No,不需要信息补全, 重新输入
        4、找到路径,返回路径信息和No,不需要信息补全

    """
    uri = neo4j_uri
    driver = GraphDatabase.driver(uri, auth=(neo4j_user, neo4j_password))
    project_id = data.get("项目名称")
    storey = data.get("楼层数")
    space = data.get("房间号(名)")
    device = data.get("设备名称")

    def run_query(driver, query, params=None):
        with driver.session() as session:
            result = session.run(query, params)
            return result.data()
    
    if storey.lower() == 'null' or storey.lower() == 'none':
        storey = None
    if space.lower() == 'null' or space.lower() == 'none':
        space = None
  

    #如果没有房间信息，返回空值和需要信息补全
    if not space:
        result_list = ["", "Yes"]
        return result_list

    if storey and space:
        # 查询楼层节点
        storey_query = f"MATCH (s:Storey {{ProjectId:'{project_id}'}}) RETURN s.Name"
        storey_data = run_query(driver, storey_query)
        storey_names = [item['s.Name'] for item in storey_data]
        selected_storey = tool_agent.input(storey_names).instruct(
            f'请仔细查看以下所有楼层名称，选择一个与 {storey} 名称最接近的项,只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{storey_names}').start()
        print("slected_storey", selected_storey)
        if selected_storey.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{storey}' 的楼层信息，请检查楼层信息。")
            return result_list

        # 查询房间节点
        space_query = f"MATCH (s:Storey {{Name:'{selected_storey}', ProjectId:'{project_id}'}})-[]->(r:Space) RETURN r"
        space_data = run_query(driver, space_query)
        space_nodes = [item['r'] for item in space_data]
        unique_space_names = list(set([node['Name'] for node in space_nodes]))  # 去重房间名称
        selected_space = tool_agent.input(unique_space_names).instruct(
            f'请仔细查看以下所有的房间名称，选择一个与"{space}"名称最接近的项(例如:101房间对应101),只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{unique_space_names}').start()
        # selected_space = get_close_matches(space, unique_space_names, n=1)[0] # 找到最接近的房间名称
        print("selected_space", selected_space)
        selected_space_nodes = [node for node in space_nodes if node['Name'] in selected_space]
        if selected_space.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{space}' 对应的房间信息，请检查房间信息。")
            return result_list
        
    elif space:
        # 查询房间节点
        space_query = f"MATCH (s:Space {{ProjectId:'{project_id}'}}) RETURN s"
        space_data = run_query(driver, space_query)
        space_nodes = [item['s'] for item in space_data]
        unique_space_names = list(set([node['Name'] for node in space_nodes]))  # 去重房间名称
        selected_space = tool_agent.input(unique_space_names).instruct(
            f'请仔细查看以下所有的房间名称，选择一个与"{space}"名称最接近的项(例如:101房间对应101),只回复选择的名称，不要有其他额外的文字，如果没有找到，回复 "None" 即可。不要有其他额外的文字：{unique_space_names}').start()
        # selected_space = get_close_matches(space, unique_space_names, n=1)[0] # 找到最接近的房间名称
        print("selected_space", selected_space)
        selected_space_nodes = [node for node in space_nodes if node['Name'] in selected_space]
        if selected_space.strip().lower() == 'none':
            result_list = ["", "No"]
            print("未找到名称为 '{space}' 对应的房间信息，请检查房间信息。")
            return result_list
    
    # 查询设备节点
    device_nodes = []
    for space_node in selected_space_nodes:
        device_query = f"""
            MATCH p=shortestPath((s:Space {{ProjectId: $project_id, Name: $space_name}})-[*..15]-(d))
            WHERE NONE(n IN nodes(p) WHERE 'Storey' IN labels(n))
              AND NONE(n IN nodes(p)[1..-1] WHERE 'Space' IN labels(n))
              AND d.ProjectId = $project_id
              AND ANY(label IN labels(d) WHERE label IN ['DistributionControlElement', 'EnergyConversionDevice', 'FlowController', 'FlowMovingDevice', 'FlowTerminal', 'Proxy'])
            RETURN DISTINCT d
        """
    device_result = run_query(driver, device_query, {'project_id': space_node['ProjectId'], 'space_name': space_node['Name']})
    device_nodes.extend([dict(node['d']) for node in device_result])
    # 根据名称去重
    unique_device_names = list(set([node['Name'] for node in device_nodes]))
    print(f"去重后得到 {len(unique_device_names)} 个不同名称的设备节点。")
    print("unique_device_names", unique_device_names)

    # 分批次让 agent 进行选择
    selected_device_names = []
    batch_size = 25  # 每批次提供给 agent 的设备节点数量
    batches = [unique_device_names[i:i + batch_size] for i in range(0, len(unique_device_names), batch_size)]
    for i, batch_names in enumerate(batches, start=1):
        prompt = f'请仔细查看以下所有的设备节点名称,优先选择其中包含 "{device}" 的设备名称(可以选择多个)。只回答选择的名称,不要有其他额外的文字和信息。如果没有包含 "{device}" 的设备名称,请选择与 "{device}" 名称最接近的设备名称（可以选择多个）,只回答选择的名称,不要有其他额外的文字。如果没有接近的名称,请回复 "None":{batch_names}'
        batch_selected_names = tool_agent.input(batch_names).instruct(prompt).start()
        print(f"Batch {i} selected_device_names:", batch_selected_names)
        if batch_selected_names.strip() and batch_selected_names.strip() != "None":
            batch_selected_names = [name.strip().strip("'").strip('"') for name in batch_selected_names.split(',')]
            selected_device_names.extend(batch_selected_names)

    print("selected_device_names", selected_device_names)
    # 在设备节点列表中找到名称匹配的节点
    selected_device_nodes = [node for node in device_nodes if node['Name'] in selected_device_names]
    result_list = ["", "No"]
    if not selected_device_nodes:
        print("未找到名称为 '{device}' 对应的设备信息，请检查设备信息。")
        return result_list

    # 查询从 space 到选择的设备节点的最短路径
    all_ifc_labels = set()
    for space_node in selected_space_nodes:
        for device_node in selected_device_nodes:
            path_query = f"""
            MATCH path = shortestPath((s:Space {{ProjectId: $project_id, Name: $space_name}})-[*..15]-(d {{ProjectId: $project_id, Name: $device_name}}))
            UNWIND nodes(path) as node
            RETURN node.IfcLabel as ifc_label
            """
            path_result = run_query(driver, path_query, {'project_id': space_node['ProjectId'], 'space_name': space_node['Name'], 'device_name': device_node['Name']})
            ifc_labels = [item['ifc_label'] for item in path_result if item['ifc_label']]
            all_ifc_labels.update(ifc_labels)

    if not all_ifc_labels:
        print("未找到与设备 '{device}' 对应的设备节点路径信息,请检查设备信息。")
        return result_list

    object_ids = ','.join(all_ifc_labels)
    url = f"http://192.168.2.102:9000/index.html?ifcId={project_id}.wexBIM&&objectIds={object_ids}"
    result_list = [url, "No"]
    return result_list
