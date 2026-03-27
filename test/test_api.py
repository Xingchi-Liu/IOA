import requests
import json

url_retrieve = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/intelligenceAssistant/getDeviceStatusByDeviceIds/"
url_control = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/iotApi/putDevicePointValue"
token = "2841e14093af4111b19c72eaa8a3d82e"

params = {
                "pmsDeviceIds": [1151]
}

# params = {
#     'entity': {
#         'property': 'KG', 
#         'putDownValue': '1'
#     }, 
#     'pmsDeviceId': 1276
# }

headers={
    "Content-Type": "application/json",
    "authorization": token
}

api_response = requests.post(url_retrieve, data=json.dumps(params), headers=headers)

print(api_response.json())