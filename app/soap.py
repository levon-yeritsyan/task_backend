"""SOAP XML parsing and response helpers."""

from xml.etree import ElementTree as ET


SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
ORDER_NS = "http://tile.expert/orders"


def parse_soap_order(xml_body: bytes) -> dict:
    """Parse a SOAP XML request and extract order fields.

    Expected SOAP body format:
    <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                      xmlns:ord="http://tile.expert/orders">
      <soapenv:Body>
        <ord:CreateOrder>
          <ord:hash>abc123</ord:hash>
          <ord:token>tok456</ord:token>
          <ord:name>My Order</ord:name>
          <ord:email>user@example.com</ord:email>
          ...
        </ord:CreateOrder>
      </soapenv:Body>
    </soapenv:Envelope>
    """
    root = ET.fromstring(xml_body)

    body = root.find(f"{{{SOAP_NS}}}Body")
    if body is None:
        # Try without namespace
        body = root.find("Body")
    if body is None:
        raise ValueError("Missing SOAP Body element")

    create_order = body.find(f"{{{ORDER_NS}}}CreateOrder")
    if create_order is None:
        # Try first child of body
        create_order = list(body)[0] if len(body) > 0 else None
    if create_order is None:
        raise ValueError("Missing CreateOrder element in SOAP Body")

    fields = {}
    for child in create_order:
        # Strip namespace from tag name
        tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        fields[tag] = child.text

    return fields


def build_soap_response(order_id: int, success: bool = True, message: str = "Order created") -> str:
    """Build a SOAP XML response."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="http://tile.expert/orders">
  <soapenv:Body>
    <ord:CreateOrderResponse>
      <ord:success>{"true" if success else "false"}</ord:success>
      <ord:order_id>{order_id}</ord:order_id>
      <ord:message>{message}</ord:message>
    </ord:CreateOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>"""
