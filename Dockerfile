FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY forktrial/ forktrial/
COPY web/ web/
COPY experiments/pilot/results.json experiments/pilot/results.json
EXPOSE 7860
CMD ["uvicorn", "forktrial.app:app", "--host", "0.0.0.0", "--port", "7860"]
