FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml requirements.txt requirements-lock.txt ./
COPY src ./src
RUN python -m pip install --no-cache-dir -r requirements-lock.txt && python -m pip install --no-cache-dir --no-deps -e .
COPY dashboard ./dashboard
COPY .streamlit ./.streamlit
ENV PORT=8501
EXPOSE 8501
CMD ["sh", "-c", "python -m streamlit run dashboard/app.py --global.developmentMode false --server.address 0.0.0.0 --server.port ${PORT:-8501}"]
