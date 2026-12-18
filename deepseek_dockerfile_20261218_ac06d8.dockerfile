FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt requirements-mock.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-mock.txt
COPY mock_qureo ./mock_qureo
EXPOSE 8000
CMD ["uvicorn", "mock_qureo.server:app", "--host", "0.0.0.0", "--port", "8000"]