from flask import Flask, jsonify, request, Response
from flask_cors import CORS
from web3 import Web3
import json
import hashlib
import csv
import io
from datetime import datetime

app = Flask(__name__)
CORS(app)

w3 = Web3(Web3.HTTPProvider('http://127.0.0.1:7545'))
with open("contract_info.json", "r") as f:
    contract_data = json.load(f)

contract = w3.eth.contract(
    address=contract_data["address"],
    abi=contract_data["abi"]
)
admin_account = w3.eth.accounts[0]
esp32_wallet = w3.eth.accounts[1]

def to_bytes32(text):
    return w3.keccak(text=text)

logs = []
latest_temp = "--"
latest_humidity = "--"

@app.route("/api/status", methods=["GET"])
def get_status():
    b_id = to_bytes32("ESP32_NODE_01")
    dev_info = contract.functions.devices(b_id).call()
    is_registered = (dev_info[1] == 1)

    return jsonify({
        "connected": w3.is_connected(),
        "contractAddress": contract_data["address"],
        "blockNumber": w3.eth.block_number,
        "esp32Registered": is_registered,
        "esp32Address": esp32_wallet,
        "latestTemp": latest_temp,
        "latestHumidity": latest_humidity,
        "totalRecords": len(logs),
        "logs": logs
    })

@app.route("/api/register", methods=["POST"])
def register_esp32():
    data = request.json or {}
    device_id = data.get("device_id", "ESP32_NODE_01")
    b_id = to_bytes32(device_id)
    dev_info = contract.functions.devices(b_id).call()

    if dev_info[1] == 1:
        return jsonify({"status": "ALREADY_REGISTERED", "message": f"{device_id} pehle se Blockchain mein registered hai!"})

    tx = contract.functions.registerDevice(b_id, esp32_wallet).transact({'from': admin_account})
    receipt = w3.eth.wait_for_transaction_receipt(tx)
    return jsonify({
        "status": "REGISTERED",
        "txHash": receipt.transactionHash.hex(),
        "message": f"{device_id} Blockchain par register ho gaya!"
    })

@app.route("/api/iot-data", methods=["POST"])
def receive_iot_data():
    global latest_temp, latest_humidity
    data = request.json
    device_id = data.get("device_id", "ESP32_NODE_01")
    temp = data.get("temperature")
    humidity = data.get("humidity")
    tampered = data.get("tampered", False)

    b_id = to_bytes32(device_id)
    dev_info = contract.functions.devices(b_id).call()
    is_registered = (dev_info[1] == 1)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    raw_payload = f"{device_id}|T:{temp}|H:{humidity}|{timestamp}"
    data_hash = hashlib.sha256(raw_payload.encode()).hexdigest()

    if not is_registered:
        status = "REJECTED (UNREGISTERED)"
        reason = "Device Blockchain mein register nahi hai!"
        tx_hash = "NOT_STORED"
    elif tampered:
        status = "REJECTED (TAMPERED)"
        reason = "Data beech mein change hua — Hash mismatch!"
        tx_hash = "NOT_STORED"
    else:
        tx = w3.eth.send_transaction({
            'from': esp32_wallet,
            'to': admin_account,
            'value': 0,
            'data': w3.to_hex(text=data_hash)
        })
        receipt = w3.eth.wait_for_transaction_receipt(tx)
        tx_hash = receipt.transactionHash.hex()
        status = "VERIFIED & STORED"
        reason = "Registered ESP32 + SHA-256 Hash Stored on Chain"
        latest_temp = f"{temp}°C"
        latest_humidity = f"{humidity}%"

    entry = {
        "timestamp": timestamp,
        "device_id": device_id,
        "temperature": f"{temp}°C",
        "humidity": f"{humidity}%",
        "sha256_hash": data_hash,
        "status": status,
        "reason": reason,
        "tx_hash": tx_hash
    }
    logs.insert(0, entry)
    return jsonify(entry)

@app.route("/api/export-excel", methods=["GET"])
def export_excel():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Timestamp", "Device ID", "Temperature", "Humidity", "SHA-256 Hash", "Blockchain Status", "Reason", "Blockchain Tx Hash"])
    for row in logs:
        writer.writerow([
            row["timestamp"], row["device_id"], row["temperature"],
            row["humidity"], row["sha256_hash"], row["status"],
            row["reason"], row["tx_hash"]
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=Trustworthy_IoT_Blockchain_Data.csv"}
    )

if __name__ == "__main__":
    print("🚀 ESP32 + Blockchain Backend Ready on http://127.0.0.1:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)