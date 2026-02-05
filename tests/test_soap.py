"""Tests for the SOAP XML parsing module."""

from app.soap import parse_soap_order, build_soap_response


SAMPLE_SOAP = b"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="http://tile.expert/orders">
  <soapenv:Body>
    <ord:CreateOrder>
      <ord:hash>testhash123456789012345678901234</ord:hash>
      <ord:token>testtoken123</ord:token>
      <ord:name>Test Order</ord:name>
      <ord:email>test@example.com</ord:email>
      <ord:client_name>Test User</ord:client_name>
      <ord:status>1</ord:status>
      <ord:pay_type>2</ord:pay_type>
      <ord:locale>it</ord:locale>
    </ord:CreateOrder>
  </soapenv:Body>
</soapenv:Envelope>"""


def test_parse_soap_order():
    fields = parse_soap_order(SAMPLE_SOAP)
    assert fields["hash"] == "testhash123456789012345678901234"
    assert fields["token"] == "testtoken123"
    assert fields["name"] == "Test Order"
    assert fields["email"] == "test@example.com"
    assert fields["client_name"] == "Test User"
    assert fields["status"] == "1"
    assert fields["pay_type"] == "2"
    assert fields["locale"] == "it"


def test_parse_soap_order_missing_body():
    bad_xml = b"""<?xml version="1.0"?>
    <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    </soapenv:Envelope>"""
    try:
        parse_soap_order(bad_xml)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "Body" in str(e)


def test_build_soap_response_success():
    resp = build_soap_response(42, success=True, message="OK")
    assert "<ord:success>true</ord:success>" in resp
    assert "<ord:order_id>42</ord:order_id>" in resp
    assert "<ord:message>OK</ord:message>" in resp


def test_build_soap_response_failure():
    resp = build_soap_response(0, success=False, message="Error occurred")
    assert "<ord:success>false</ord:success>" in resp
    assert "<ord:message>Error occurred</ord:message>" in resp
