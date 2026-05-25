#!/bin/bash
set -e

echo "=== D7 量化交易系统部署 ==="

if [ ! -f .env ]; then
    echo "错误: 未找到 .env 文件，请从 .env.example 复制并填入API密钥"
    exit 1
fi

echo "[1/3] 构建 Docker 镜像..."
docker-compose build

echo "[2/3] 启动服务..."
docker-compose up -d trading-engine dashboard

echo "[3/3] 检查服务状态..."
sleep 5
docker-compose ps

echo ""
echo "部署完成!"
echo "  Dashboard: http://localhost:8501"
echo "  交易引擎: docker logs -f d7-trading-engine"
echo ""
echo "启用做T引擎: docker-compose --profile scalp up -d scalper"
echo "停止所有服务: docker-compose down"
