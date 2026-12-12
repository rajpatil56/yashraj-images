# 03 — API & Wire-Level Network Protocol Analysis

This document specifies the exact wire-level HTTP protocol, endpoint definitions, multipart form parameters, header specifications, status codes, and asynchronous polling mechanisms reverse-engineered from iLovePDF's client runtime bundles (`app.js`, `web.js`) and public API documentation.

---

## 1. Architectural Topology & Service Roles

The iLovePDF platform separates edge coordination from worker execution across dedicated subdomains:

| Subdomain / Host | Role | Observable Protocol |
| :--- | :--- | :--- |
| `www.ilovepdf.com` | Web UI, static assets, user sessions, CSRF validation | HTTPS / HTTP 2.0 |
| `service.ilovepdf.com` | Central API gateway, task initialization, authentication, usage accounting | REST JSON / Bearer JWT |
| `api[1-113].ilovepdf.com` | Distributed European/Global worker nodes performing chunked file uploads and heavy compute | Multipart POST / Stream GET |
| `api[1-9]-c-in.ilovepdf.com` | Regional edge workers (e.g., Cloudflare-routed India nodes for fast domestic ingest) | Multipart POST / Stream GET |

---

## 2. Authentication & Session Protocol

### Confirmed Observations:
1. Every client session receives a signed JSON Web Token (JWT) embedded in `ilovepdfConfig.token`.
2. All subsequent calls to worker endpoints require an `Authorization` header:
   ```http
   Authorization: Bearer <jwt_token>
   Accept: application/json
   ```
3. A CSRF token (`_csrf-ilovepdf`) is required for browser POST requests directed to the root domain (`www.ilovepdf.com`).

---

## 3. Asynchronous Task Lifecycle

The standard task lifecycle across all multi-file or heavy tools consists of five sequential phases:

```
[Client]                                                        [Worker API Node]
   |                                                                    |
   |---- 1. POST /v1/start (or tool initialization) ------------------>|
   |     Returns: { "server": "api42-c-in...", "task": "task_id" }      |
   |<-------------------------------------------------------------------|
   |                                                                    |
   |---- 2. POST /v1/upload (Chunked or single file) ------------------>|
   |     Multipart: task, file, name                                    |
   |     Returns: { "server_filename": "node_hash.pdf" }                |
   |<-------------------------------------------------------------------|
   |                                                                    |
   |---- 3. POST /v1/process ------------------------------------------>|
   |     Multipart: task, tool, files[], tool_options...                |
   |     Returns: { "status": "TaskProcessing", ... }                   |
   |<-------------------------------------------------------------------|
   |                                                                    |
   |---- 4. GET /v1/task/{task_id} (Polling loop ~1.5s interval) ------>|
   |     Returns: { "status": "TaskSuccess", "timer": 0.42 }            |
   |<-------------------------------------------------------------------|
   |                                                                    |
   |---- 5. GET /v1/download/{task_id} -------------------------------->|
   |     Binary octet-stream file payload                               |
   |<-------------------------------------------------------------------|
```

---

## 4. Endpoint Specifications

### 4.1. Task Initiation (`POST /v1/start/{tool}`)
- **Endpoint:** `https://service.ilovepdf.com/v1/start/{tool}` (or direct worker assignment from `ilovepdfConfig.servers`).
- **HTTP Method:** `POST` or `GET`.
- **Headers:** `Authorization: Bearer <token>`.
- **Response Structure (JSON, 200 OK):**
  ```json
  {
    "server": "api42-c-in.ilovepdf.com",
    "task": "q8x7k9p2m4n1v0z3",
    "remaining_credits": 250
  }
  ```

### 4.2. File Upload (`POST /v1/upload`)
- **Endpoint:** `https://{workerServer}/v1/upload`
- **HTTP Method:** `POST`
- **Content-Type:** `multipart/form-data; boundary=---------------------------...`
- **Headers:**
  ```http
  Authorization: Bearer <token>
  Accept: application/json
  ```
- **Multipart Form Fields:**
  - `task` (String, required): The task ID returned by the start call.
  - `file` (Binary, required): The raw file stream or chunk slice.
  - `name` (String, required): Original filename (e.g. `report.pdf`).
  - `chunk` (Integer, optional): Zero-based chunk index if chunked uploading is active.
  - `chunks` (Integer, optional): Total chunk count.
  - `preview` (Integer, optional): `1` if the client requests rendering thumbnail previews; `0` otherwise.
  - `pdfinfo` (Integer, optional): `1` to return page count, dimensions, and encryption status.
- **Response Structure (JSON, 200 OK):**
  ```json
  {
    "server_filename": "upload_9f8d7c6b5a4e3d2c1b0a_original.pdf",
    "filename": "report.pdf",
    "filesize": 1048576,
    "pages": 12,
    "encrypted": false
  }
  ```

### 4.3. URL File Ingest (`POST /v1/upload` via Cloud Source)
- **Multipart Fields:**
  - `task` (String, required): Task ID.
  - `cloud_file` (String, required): Valid public HTTP/HTTPS URL.
  - `cloud_source` (String, required): Set to `"public"`.
- **Behavior:** The worker server initiates an egress HTTP stream to pull the file directly into its temporary storage volume.

### 4.4. Task Execution (`POST /v1/process`)
- **Endpoint:** `https://{workerServer}/v1/process`
- **HTTP Method:** `POST`
- **Content-Type:** `multipart/form-data`
- **Multipart Parameters:**
  - `task` (String, required): Task identifier.
  - `tool` (String, required): Internal tool identifier (e.g. `"merge"`, `"compress"`, `"split"`, `"pdfoffice"`).
  - `files[0][server_filename]` (String, required): File reference returned from upload.
  - `files[0][filename]` (String, required): Display filename.
  - `files[0][pages]` (String, optional): Target pages (e.g. `"all"`, `"1-5"`).
  - `files[1][server_filename]` (String, optional): Additional files for multi-file tools.
  - `output_filename` (String, optional): Base filename for generated output.
  - `packaged_filename` (String, optional): Base filename for generated ZIP archive.
  - Tool-specific parameters (e.g. `compression_level`, `orientation`, `dpi`, `conformance`).
- **Response Structure (JSON, 200 OK):**
  ```json
  {
    "download_filename": "report_compressed.pdf",
    "filesize": 345120,
    "output_filesize": 345120,
    "output_filenumber": 1,
    "output_extensions": ["pdf"],
    "status": "TaskSuccess",
    "timer": 0.428
  }
  ```

### 4.5. Task Status Polling (`GET /v1/task/{task_id}`)
- **Endpoint:** `https://{workerServer}/v1/task/{task_id}`
- **HTTP Method:** `GET`
- **Observable Polling Behavior:**
  - Polling interval: ~1200ms to 2000ms.
  - Terminal statuses:
    - `"TaskProcessing"`: Still executing in Celery/background queue. Client continues polling.
    - `"TaskSuccess"`: Processing finished successfully. Client proceeds to download.
    - `"TaskError"`: Processing failed. Response contains an error object.
    - `"TaskNotFound"` (404 / 400): Task expired or already deleted.

### 4.6. File Download (`GET /v1/download/{task_id}`)
- **Endpoint:** `https://{workerServer}/v1/download/{task_id}`
- **HTTP Method:** `GET`
- **Response Headers:**
  ```http
  Content-Type: application/pdf  (or application/zip)
  Content-Disposition: attachment; filename="ilovepdf_merged.pdf"
  Content-Length: 345120
  Cache-Control: no-cache, no-store, must-revalidate
  ```

### 4.7. One-Step Task Direct Execution (`POST /v1/run`)
- **Endpoint:** `https://{workerServer}/v1/run`
- **HTTP Method:** `POST`
- **Purpose:** Synchronous execution endpoint used by lightweight programmatic integrations or single-file tools.
- **Multipart Fields:**
  - `tool`: Tool name.
  - `file`: Raw binary file stream.
  - `name`: Filename.
  - `output_filename`: Desired output filename.
  - `download`: `"0"` if JSON status is desired; `"1"` (or omitted) to stream the resulting binary immediately in the HTTP response.

### 4.8. Chained Task Pipeline (`POST /v1/task/next`)
- **Endpoint:** `https://{workerServer}/v1/task/next`
- **HTTP Method:** `POST`
- **Purpose:** Allows the user to take the output of one completed tool (e.g. Merged PDF) and immediately feed it as the input of another tool (e.g. Compress PDF) without re-uploading from the client browser.
- **Multipart Fields:**
  - `task`: Current task ID.
  - `tool`: Subsequent tool name (e.g. `"compress"`).
  - `worker`: Current worker server hostname.
  - `thumbnails`: `"1"` to regenerate thumbnail previews.

---

## 5. Distinction Matrix: Confirmed vs Inferred

| Architectural Layer | Observation Status | Evidence Source |
| :--- | :--- | :--- |
| **HTTP URLs, Query Params, Form Fields** | **Confirmed Observation** | Verified in client JS bundle (`app.js`), Plupload options, and network dispatch routines. |
| **JWT Bearer Token Header Authentication** | **Confirmed Observation** | Verified in `app.js` `getHeaders()` method and network requests. |
| **Status Polling Intervals & Responses** | **Confirmed Observation** | Verified in `app.js` `getTask()` recursive polling implementation. |
| **Dynamic Subdomain DNS Load Balancing** | **Confirmed Observation** | Verified in `changeDNSServer()` logic (`.replace('.', '-cf.')` for fallback). |
| **Internal C++ / Python Engine Libraries** | **Strong Technical Inference** | Deduced from PDF generation tags (`qpdf`, `MuPDF`, `LibreOffice`, `Tesseract` markers in document metadata). |
| **Private Queue Topology / Message Broker** | **Strong Technical Inference** | Deduced from task state progression (`TaskProcessing` -> `TaskSuccess`) matching Celery / Redis task queue semantics. |
| **Proprietary Cluster Scheduling Source Code** | **Unknown Internal Detail** | Server-side routing internals are proprietary; Yashraj Images will replace this with Celery worker pools. |
