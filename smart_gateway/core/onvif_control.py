import requests
import xml.etree.ElementTree as ET
import time
from urllib.parse import urlparse

# XML Namespaces
NS = {
    's': 'http://www.w3.org/2003/05/soap-envelope',
    'tds': 'http://www.onvif.org/ver10/device/wsdl',
    'trt': 'http://www.onvif.org/ver10/media/wsdl',
    'tptz': 'http://www.onvif.org/ver20/ptz/wsdl',
    'tt': 'http://www.onvif.org/ver10/schema'
}

class OnvifController:
    def __init__(self, ip, port, username, password):
        self.ip = ip
        self.port = port
        self.username = username
        self.password = password
        self.base_url = f"http://{ip}:{port}/onvif/device_service"
        self.media_url = None
        self.ptz_url = None
        self.profiles = []

    def _send_soap(self, url, body_content):
        # Basic Auth is often supported, but ONVIF standard uses WS-Security (UsernameToken).
        # Many cameras support HTTP Basic Auth for simplicity or as a fallback.
        # For this implementation, we will try HTTP Basic Auth first as it's easier to implement without a heavy crypto lib.
        # If needed, we can implement WS-Security UsernameToken Digest.
        
        envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl" xmlns:tt="http://www.onvif.org/ver10/schema" xmlns:trt="http://www.onvif.org/ver10/media/wsdl" xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl">
  <s:Body>
    {body_content}
  </s:Body>
</s:Envelope>"""
        
        headers = {'Content-Type': 'application/soap+xml; charset=utf-8'}
        try:
            # Try with Basic Auth
            response = requests.post(url, data=envelope, headers=headers, auth=(self.username, self.password), timeout=5)
            response.raise_for_status()
            return response.content
        except requests.RequestException as e:
            print(f"SOAP request failed: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text}")
            raise

    def _parse_value(self, xml_bytes, tag_name):
        root = ET.fromstring(xml_bytes)
        # Remove namespaces for easier searching
        for elem in root.iter():
            if '}' in elem.tag:
                elem.tag = elem.tag.split('}', 1)[1]
        
        found = root.find(f".//{tag_name}")
        return found.text if found is not None else None

    def _parse_list(self, xml_bytes, tag_name):
        root = ET.fromstring(xml_bytes)
        for elem in root.iter():
            if '}' in elem.tag:
                elem.tag = elem.tag.split('}', 1)[1]
        return root.findall(f".//{tag_name}")

    def get_device_info(self):
        body = """<tds:GetDeviceInformation/>"""
        resp = self._send_soap(self.base_url, body)
        
        manufacturer = self._parse_value(resp, "Manufacturer")
        model = self._parse_value(resp, "Model")
        serial = self._parse_value(resp, "SerialNumber")
        return {"manufacturer": manufacturer, "model": model, "serial": serial}

    def initialize(self):
        # 1. GetCapabilities to find Media and PTZ service URLs
        body = """<tds:GetCapabilities>
            <tds:Category>All</tds:Category>
        </tds:GetCapabilities>"""
        
        resp = self._send_soap(self.base_url, body)
        
        root = ET.fromstring(resp)
        for elem in root.iter():
            if '}' in elem.tag:
                elem.tag = elem.tag.split('}', 1)[1]
        
        # Find Media Service URL
        media = root.find(".//Media/XAddr")
        if media is not None:
            self.media_url = media.text
            
        # Find PTZ Service URL
        ptz = root.find(".//PTZ/XAddr")
        if ptz is not None:
            self.ptz_url = ptz.text
            
        if not self.media_url:
            raise Exception("Media service not found")

        # 2. GetProfiles
        self.get_profiles()

    def get_profiles(self):
        body = "<trt:GetProfiles/>"
        resp = self._send_soap(self.media_url, body)
        
        profiles_xml = self._parse_list(resp, "Profiles")
        self.profiles = []
        for p in profiles_xml:
            token = p.attrib.get('token')
            name = p.find('Name').text if p.find('Name') is not None else "Unknown"
            self.profiles.append({'token': token, 'name': name})
        return self.profiles

    def get_stream_uri(self, profile_token):
        body = f"""<trt:GetStreamUri>
            <trt:StreamSetup>
                <tt:Stream>RTP-Unicast</tt:Stream>
                <tt:Transport>
                    <tt:Protocol>RTSP</tt:Protocol>
                </tt:Transport>
            </trt:StreamSetup>
            <trt:ProfileToken>{profile_token}</trt:ProfileToken>
        </trt:GetStreamUri>"""
        resp = self._send_soap(self.media_url, body)
        return self._parse_value(resp, "Uri")

    def get_snapshot_uri(self, profile_token):
        body = f"""<trt:GetSnapshotUri>
            <trt:ProfileToken>{profile_token}</trt:ProfileToken>
        </trt:GetSnapshotUri>"""
        resp = self._send_soap(self.media_url, body)
        return self._parse_value(resp, "Uri")

    def ptz_continuous_move(self, profile_token, pan, tilt, zoom, timeout=None):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
            
        timeout_str = ""
        if timeout:
            timeout_str = f"<tptz:Timeout>PT{timeout}S</tptz:Timeout>"

        body = f"""<tptz:ContinuousMove>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
            <tptz:Velocity>
                <tt:PanTilt x="{pan}" y="{tilt}" space="http://www.onvif.org/ver10/tptz/PanTiltSpaces/VelocityGenericSpace"/>
                <tt:Zoom x="{zoom}" space="http://www.onvif.org/ver10/tptz/ZoomSpaces/VelocityGenericSpace"/>
            </tptz:Velocity>
            {timeout_str}
        </tptz:ContinuousMove>"""
        self._send_soap(self.ptz_url, body)

    def ptz_stop(self, profile_token):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
        body = f"""<tptz:Stop>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
            <tptz:PanTilt>true</tptz:PanTilt>
            <tptz:Zoom>true</tptz:Zoom>
        </tptz:Stop>"""
        self._send_soap(self.ptz_url, body)

    def ptz_absolute_move(self, profile_token, pan, tilt, zoom):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
        body = f"""<tptz:AbsoluteMove>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
            <tptz:Position>
                <tt:PanTilt x="{pan}" y="{tilt}" space="http://www.onvif.org/ver10/tptz/PanTiltSpaces/PositionGenericSpace"/>
                <tt:Zoom x="{zoom}" space="http://www.onvif.org/ver10/tptz/ZoomSpaces/PositionGenericSpace"/>
            </tptz:Position>
        </tptz:AbsoluteMove>"""
        self._send_soap(self.ptz_url, body)

    def ptz_relative_move(self, profile_token, pan, tilt, zoom):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
        body = f"""<tptz:RelativeMove>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
            <tptz:Translation>
                <tt:PanTilt x="{pan}" y="{tilt}" space="http://www.onvif.org/ver10/tptz/PanTiltSpaces/TranslationGenericSpace"/>
                <tt:Zoom x="{zoom}" space="http://www.onvif.org/ver10/tptz/ZoomSpaces/TranslationGenericSpace"/>
            </tptz:Translation>
        </tptz:RelativeMove>"""
        self._send_soap(self.ptz_url, body)

    def get_presets(self, profile_token):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
        body = f"""<tptz:GetPresets>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
        </tptz:GetPresets>"""
        resp = self._send_soap(self.ptz_url, body)
        
        presets_xml = self._parse_list(resp, "Preset")
        presets = []
        for p in presets_xml:
            token = p.attrib.get('token')
            name = p.find('Name').text if p.find('Name') is not None else token
            presets.append({'token': token, 'name': name})
        return presets

    def goto_preset(self, profile_token, preset_token):
        if not self.ptz_url:
            raise Exception("PTZ service not available")
        body = f"""<tptz:GotoPreset>
            <tptz:ProfileToken>{profile_token}</tptz:ProfileToken>
            <tptz:PresetToken>{preset_token}</tptz:PresetToken>
        </tptz:GotoPreset>"""
        self._send_soap(self.ptz_url, body)

