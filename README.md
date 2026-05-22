# 冷链货车多温区温度漂移预测服务

基于 LSTM 神经网络的冷链运输温度异常预测系统，通过物联网平台实时采集多温区温度数据，经过去噪清洗后，使用轻量级 LSTM 模型预测未来 15 分钟内是否会发生温度超标漂移，并通过 Webhook 自动通知驾驶员和调度员。

## 系统架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  IoT 平台   │────▶│  数据采集   │────▶│  LSTM 预测  │────▶│  报警中心   │
│  (模拟/真实) │     │  清洗模块   │     │  漂移检测   │     │  Webhook    │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

## 模块说明

### 1. 数据采集清洗模块 (Python)
- **文件**: `data_collector/`
- **功能**:
  - 定时从物联网平台拉取温度时序数据
  - 支持冷冻区(-25°C~-18°C)、冷藏区(2°C~8°C)、常温区(10°C~30°C)等多温区
  - 中值滤波去噪 + 异常值检测
  - 滑动平均平滑处理
- **入口**: `python data_collector/main.py`

### 2. LSTM 预测模块 (Python)
- **文件**: `predictor/`
- **功能**:
  - 加载轻量级 LSTM 模型
  - 根据过去 1 小时的温度走势
  - 预测未来 15 分钟的温度变化
  - 检测是否会超出温区阈值
  - 计算漂移概率和严重程度
- **入口**: `python predictor/main.py`

### 3. 报警中心模块 (Java/Spring Boot)
- **文件**: `alert_center/`
- **功能**:
  - 接收预测模块的报警信息
  - 通过 Webhook 路由给对应的驾驶员和调度员
  - 支持批量报警处理
  - 报警记录查询和统计
- **入口**: `mvn spring-boot:run` (在 alert_center 目录下)

## 温区配置

编辑 `config/zones.json` 配置温区信息:

```json
{
  "zone_id": "FREEZER_001",
  "zone_name": "冷冻区",
  "truck_id": "TRUCK-001",
  "temperature_lower": -25.0,
  "temperature_upper": -18.0,
  "driver_id": "DRV001",
  "driver_name": "张师傅",
  "driver_phone": "13800138001"
}
```

## 快速开始

### 1. 安装依赖

```bash
# Python 依赖
pip install -r requirements.txt

# Java 依赖 (Maven)
cd alert_center && mvn dependency:resolve
```

### 2. 训练 LSTM 模型

```bash
python scripts/train_lstm.py
```

### 3. 启动完整系统

```bash
./start.sh --full
```

或分别启动各模块：

```bash
# 启动 IoT 数据模拟器
python scripts/iot_simulator.py

# 启动数据采集清洗
python data_collector/main.py

# 启动预测服务
python predictor/main.py

# 启动报警中心
cd alert_center && mvn spring-boot:run
```

### 4. 运行集成测试

```bash
python scripts/integration_test.py
```

## API 接口

### 报警中心 API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/alerts/batch` | 批量接收报警 |
| POST | `/api/alerts/single` | 接收单条报警 |
| GET | `/api/alerts/{alertId}` | 查询报警详情 |
| GET | `/api/alerts/recent` | 查询最近报警 |
| GET | `/api/alerts/severity/{severity}` | 按严重程度查询 |
| GET | `/api/alerts/truck/{truckId}` | 按车辆查询 |
| GET | `/api/alerts/stats` | 获取报警统计 |
| GET | `/api/alerts/health` | 健康检查 |

## 报警严重级别

| 级别 | 条件 | 处理建议 |
|------|------|----------|
| HIGH | 预测将超出温度阈值 | 立即停车检查 |
| MEDIUM | 预测将进入警告区域 | 加强监控 |
| LOW | 温度在正常范围内 | 正常运行 |

## 数据流向

1. **IoT 平台** → 原始温度数据
2. **数据采集模块** → 去噪清洗后的数据
3. **预测模块** → 预测结果 + 漂移分析
4. **报警中心** → Webhook 通知驾驶员/调度员

## 项目结构

```
m3/
├── config/
│   ├── config.yaml          # 系统配置
│   └── zones.json           # 温区配置
├── data_collector/          # 数据采集清洗模块
│   ├── main.py
│   ├── collector.py
│   ├── cleaner.py
│   └── config.py
├── predictor/               # LSTM 预测模块
│   ├── main.py
│   ├── predictor.py
│   └── model/               # 模型文件目录
├── alert_center/            # Java 报警中心
│   ├── pom.xml
│   └── src/main/java/com/coldchain/alert/
│       ├── AlertCenterApplication.java
│       ├── config/
│       ├── controller/
│       ├── service/
│       └── model/
├── scripts/
│   ├── iot_simulator.py     # IoT 数据模拟器
│   ├── train_lstm.py        # LSTM 模型训练
│   └── integration_test.py  # 集成测试
├── data/                    # 数据存储目录
│   ├── raw/                 # 原始数据
│   └── cleaned/             # 清洗后数据
├── requirements.txt         # Python 依赖
└── start.sh                 # 启动脚本
```

## 注意事项

1. **模型训练**: 首次使用需运行 `train_lstm.py` 训练模型
2. **IoT 平台对接**: 修改 `config/config.yaml` 中的 `iot_platform` 配置
3. **Webhook 地址**: 修改 `config/config.yaml` 和 `alert_center/src/main/resources/application.yml`
4. **温区阈值**: 根据实际货物需求调整 `config/zones.json` 中的温度范围
