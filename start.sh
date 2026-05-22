#!/bin/bash

# Cold Chain Temperature Predictor - Start Script
# Usage: ./start.sh [--full] [--collector] [--predictor] [--alert-center]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

start_alert_center() {
    log_info "Starting Alert Center (Java Spring Boot)..."
    cd alert_center
    mvn spring-boot:run -Dspring-boot.run.arguments="--server.port=8080" &
    ALERT_PID=$!
    log_info "Alert Center started with PID: $ALERT_PID"
    cd "$SCRIPT_DIR"
}

start_data_collector() {
    log_info "Starting Data Collector (Python)..."
    python data_collector/main.py &
    COLLECTOR_PID=$!
    log_info "Data Collector started with PID: $COLLECTOR_PID"
}

start_predictor() {
    log_info "Starting Predictor (Python)..."
    python predictor/main.py &
    PREDICTOR_PID=$!
    log_info "Predictor started with PID: $PREDICTOR_PID"
}

start_iot_simulator() {
    log_info "Starting IoT Simulator (Python)..."
    python scripts/iot_simulator.py &
    SIM_PID=$!
    log_info "IoT Simulator started with PID: $SIM_PID"
}

stop_all() {
    log_info "Stopping all services..."
    if [ -n "$ALERT_PID" ]; then kill $ALERT_PID 2>/dev/null; fi
    if [ -n "$COLLECTOR_PID" ]; then kill $COLLECTOR_PID 2>/dev/null; fi
    if [ -n "$PREDICTOR_PID" ]; then kill $PREDICTOR_PID 2>/dev/null; fi
    if [ -n "$SIM_PID" ]; then kill $SIM_PID 2>/dev/null; fi
    log_info "All services stopped"
}

trap stop_all SIGINT SIGTERM

case "${1:-}" in
    --full)
        log_info "Starting full system..."
        start_alert_center
        sleep 5
        start_iot_simulator
        sleep 2
        start_data_collector
        sleep 2
        start_predictor
        log_info "Full system started!"
        wait
        ;;
    --collector)
        start_data_collector
        wait $COLLECTOR_PID
        ;;
    --predictor)
        start_predictor
        wait $PREDICTOR_PID
        ;;
    --alert-center)
        start_alert_center
        wait $ALERT_PID
        ;;
    --simulator)
        start_iot_simulator
        wait $SIM_PID
        ;;
    --train)
        log_info "Training LSTM model..."
        python scripts/train_lstm.py
        ;;
    --help)
        echo "Cold Chain Temperature Predictor"
        echo ""
        echo "Usage: ./start.sh [OPTION]"
        echo ""
        echo "Options:"
        echo "  --full          Start all services (Alert Center, IoT Simulator, Collector, Predictor)"
        echo "  --collector     Start Data Collector only"
        echo "  --predictor     Start Predictor only"
        echo "  --alert-center  Start Alert Center only"
        echo "  --simulator     Start IoT Simulator only"
        echo "  --train         Train the LSTM model"
        echo "  --help          Show this help message"
        ;;
    *)
        log_error "Invalid option. Use --help for usage information."
        exit 1
        ;;
esac
