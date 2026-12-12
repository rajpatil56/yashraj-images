import pytest
import httpx
from unittest.mock import AsyncMock, patch
from backend.services.stirling_client import StirlingClient, run_sync
from backend.utils.exceptions import PDFProcessingError, PasswordRequiredError, ValidationError


@pytest.fixture
def client():
    return StirlingClient(base_url="http://test-stirling:8080", api_key="test-key-123", timeout=10)


def test_stirling_client_headers(client):
    headers = client._get_headers()
    assert headers["X-API-KEY"] == "test-key-123"


def test_stirling_client_headers_empty():
    c = StirlingClient(base_url="http://test-stirling:8080", api_key="", timeout=10)
    headers = c._get_headers()
    assert "X-API-KEY" not in headers


@pytest.mark.anyio
async def test_stirling_check_health_online(client):
    mock_response = httpx.Response(200, json={"status": "UP"})
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        res = await client.check_health()
        assert res["online"] is True
        assert res["url"] == "http://test-stirling:8080"
        assert res["auth_configured"] is True


@pytest.mark.anyio
async def test_stirling_check_health_offline(client):
    with patch("httpx.AsyncClient.get", side_effect=httpx.ConnectError("Connection refused")):
        res = await client.check_health()
        assert res["online"] is False
        assert "Service unreachable" in res["error"]


@pytest.mark.anyio
async def test_stirling_auth_error_handling(client):
    mock_response = httpx.Response(401, text="Unauthorized: Invalid API Key")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        with pytest.raises(PDFProcessingError) as exc_info:
            await client.merge_pdfs([b"%PDF-1.4 test"], ["doc.pdf"])
        assert "authentication failure" in str(exc_info.value).lower()


@pytest.mark.anyio
async def test_stirling_password_error_handling(client):
    mock_response = httpx.Response(400, text="Password required for encrypted PDF")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        with pytest.raises(PasswordRequiredError):
            await client.unlock_pdf(b"%PDF-1.4 encrypted", password="wrong")


@pytest.mark.anyio
async def test_stirling_rate_limit_handling(client):
    mock_response = httpx.Response(429, text="Too Many Requests")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        with pytest.raises(PDFProcessingError) as exc_info:
            await client.compress_pdf(b"%PDF-1.4 test")
        assert "rate limit" in str(exc_info.value).lower()


def test_run_sync_execution():
    async def sample_coro():
        return "async_result"

    result = run_sync(sample_coro())
    assert result == "async_result"


@pytest.mark.anyio
async def test_stirling_pdf_to_excel_conversion(client):
    csv_sample = b"Col1,Col2,Col3\n100,200,300\nTotal,500,800"
    mock_response = httpx.Response(200, content=csv_sample)
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        xlsx_bytes = await client.pdf_to_excel(b"%PDF-1.4 sample")
        assert len(xlsx_bytes) > 200
        # Valid xlsx is a ZIP starting with PK\x03\x04
        assert xlsx_bytes[:4] == b"PK\x03\x04"


@pytest.mark.anyio
async def test_stirling_edit_pdf(client):
    mock_response = httpx.Response(200, content=b"%PDF-1.4 edited")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        out_pdf = await client.edit_pdf(b"%PDF-1.4 original", annotations="Confidential Stamp")
        assert out_pdf == b"%PDF-1.4 edited"


@pytest.mark.anyio
async def test_stirling_images_to_pdf_filenames(client):
    mock_response = httpx.Response(200, content=b"%PDF-1.4 image_doc")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        out_pdf = await client.images_to_pdf([b"\xff\xd8\xff dummy"], filenames=["document.pdf"])
        assert out_pdf == b"%PDF-1.4 image_doc"
        # Verify it passed image extension to Stirling
        call_files = mock_post.call_args[1]["files"]
        assert call_files[0][1][0] == "image_1.jpg"


@pytest.mark.anyio
async def test_stirling_scan_pdf(client):
    mock_response = httpx.Response(200, content=b"%PDF-1.4 scanned_doc")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        out_pdf = await client.scan_pdf(b"%PDF-1.4 sample")
        assert out_pdf == b"%PDF-1.4 scanned_doc"
        assert mock_post.call_args[0][0] == "http://test-stirling:8080/api/v1/misc/scanner-effect"


@pytest.mark.anyio
async def test_stirling_pdf_to_presentation(client):
    mock_response = httpx.Response(200, content=b"PK\x03\x04 pptx_doc")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        out_pptx = await client.pdf_to_presentation(b"%PDF-1.4 sample")
        assert out_pptx == b"PK\x03\x04 pptx_doc"
        assert mock_post.call_args[0][0] == "http://test-stirling:8080/api/v1/convert/pdf/presentation"


@pytest.mark.anyio
async def test_stirling_pdf_to_images(client):
    mock_response = httpx.Response(200, content=b"\xff\xd8\xff jpg_data")
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        out_img = await client.pdf_to_images(b"%PDF-1.4 sample", image_format="jpeg")
        assert out_img == b"\xff\xd8\xff jpg_data"
        assert mock_post.call_args[0][0] == "http://test-stirling:8080/api/v1/convert/pdf/img"
