from web3 import Web3
from solcx import compile_source, install_solc
import json

install_solc('0.8.20')

contract_source = '''
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract DeviceRegistry {
    enum Status { NONE, ACTIVE, REVOKED }

    struct Device {
        address addr;
        Status status;
        uint256 registeredAt;
    }

    address public immutable admin;
    mapping(bytes32 => Device) public devices;

    event Registered(bytes32 indexed id, address addr);
    event Revoked(bytes32 indexed id);

    constructor() {
        admin = msg.sender;
    }

    modifier onlyAdmin() {
        require(msg.sender == admin, "Not admin");
        _;
    }

    function registerDevice(bytes32 id, address a) external onlyAdmin {
        require(devices[id].status == Status.NONE, "ID already used");
        require(a != address(0), "Invalid address");
        devices[id] = Device(a, Status.ACTIVE, block.timestamp);
        emit Registered(id, a);
    }

    function revokeDevice(bytes32 id) external onlyAdmin {
        require(devices[id].status == Status.ACTIVE, "Not active");
        devices[id].status = Status.REVOKED;
        emit Revoked(id);
    }
}
'''

compiled_sol = compile_source(contract_source, solc_version='0.8.20', evm_version='paris', output_values=['abi', 'bin'])
contract_id, contract_interface = compiled_sol.popitem()
abi = contract_interface['abi']
bytecode = contract_interface['bin']

w3 = Web3(Web3.HTTPProvider('http://127.0.0.1:7545'))
if not w3.is_connected():
    print("❌ Ganache se connect nahi hua! Check karo ki Ganache app chalu hai.")
    exit()

w3.eth.default_account = w3.eth.accounts[0]
DeviceRegistry = w3.eth.contract(abi=abi, bytecode=bytecode)
tx_hash = DeviceRegistry.constructor().transact()
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

print(f"✅ Contract Successfully Deployed!")
print(f"Contract Address: {tx_receipt.contractAddress}")

with open("contract_info.json", "w") as f:
    json.dump({"address": tx_receipt.contractAddress, "abi": abi}, f, indent=2)
print("💾 Saved to contract_info.json")