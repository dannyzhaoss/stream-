import socket
import uuid
import time
import re

# WS-Discovery Probe
WS_DISCOVERY_PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
            xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
            xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
            xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
    <e:Header>
        <w:MessageID>uuid:{uuid}</w:MessageID>
        <w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
        <w:Action a:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
    </e:Header>
    <e:Body>
        <d:Probe>
        </d:Probe>
    </e:Body>
</e:Envelope>"""

def debug_discovery(timeout=5):
    MCAST_GRP = '239.255.255.250'
    MCAST_PORT = 3702
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.settimeout(timeout)
    
    msg_id = uuid.uuid4()
    msg = WS_DISCOVERY_PROBE.format(uuid=msg_id)
    
    print(f"Sending probe with MessageID: {msg_id}")
    # Multicast
    sock.sendto(msg.encode('utf-8'), (MCAST_GRP, MCAST_PORT))
    
    # Broadcast attempt
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    print("Sending Broadcast probe to 192.168.0.255:3702")
    sock.sendto(msg.encode('utf-8'), ('192.168.0.255', 3702))
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            data, addr = sock.recvfrom(65535)
            print(f"\nReceived response from {addr[0]}:{addr[1]}")
            content = data.decode('utf-8', errors='ignore')
            print(f"Length: {len(content)}")
            
            if 'ProbeMatch' in content or 'd:ProbeMatch' in content:
                print("  Type: ProbeMatch (Valid)")
            else:
                print("  Type: Other/Unknown")
                
            # Extract XAddrs
            xaddrs_match = re.search(r'XAddrs>([^<]+)<', content)
            if xaddrs_match:
                print(f"  XAddrs: {xaddrs_match.group(1)}")
            else:
                print("  XAddrs: Not found")
                
            # Extract Scopes
            scopes_match = re.search(r'Scopes>([^<]+)<', content)
            if scopes_match:
                print(f"  Scopes: {scopes_match.group(1)[:100]}...") # Truncate
            
        except socket.timeout:
            print("\nTimeout reached.")
            break
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    debug_discovery()
