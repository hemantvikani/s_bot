import urllib.request, urllib.error, json, sys
url='http://127.0.0.1:8001/api/chroma_debug'
print('Requesting', url)
req=urllib.request.Request(url)
try:
    resp=urllib.request.urlopen(req, timeout=10)
    print('Status', resp.status)
    data=json.load(resp)
    import pprint
    pprint.pprint(data)
except urllib.error.HTTPError as e:
    print('HTTPError', e.code)
    try:
        print(e.read().decode())
    except Exception:
        pass
except Exception as e:
    import traceback
    traceback.print_exc()
    sys.exit(1)
