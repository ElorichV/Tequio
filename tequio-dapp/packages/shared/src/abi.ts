// Generado por contracts/scripts/export-abi.js. No editar a mano.
export const TEQUIO_REGISTRY_ABI = [
  {
    "inputs": [
      {
        "internalType": "address",
        "name": "initialRelayer",
        "type": "address"
      }
    ],
    "stateMutability": "nonpayable",
    "type": "constructor"
  },
  {
    "inputs": [],
    "name": "AlreadyAnchored",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "DeliveryNotRequired",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "InvalidInput",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "InvalidOtp",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "NotOwner",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "NotPaid",
    "type": "error"
  },
  {
    "inputs": [],
    "name": "NotRelayer",
    "type": "error"
  },
  {
    "anonymous": false,
    "inputs": [
      {
        "indexed": true,
        "internalType": "bytes32",
        "name": "saleHash",
        "type": "bytes32"
      },
      {
        "indexed": true,
        "internalType": "bytes32",
        "name": "merchantIdHash",
        "type": "bytes32"
      },
      {
        "indexed": false,
        "internalType": "uint64",
        "name": "deliveredAt",
        "type": "uint64"
      }
    ],
    "name": "DeliveryConfirmed",
    "type": "event"
  },
  {
    "anonymous": false,
    "inputs": [
      {
        "indexed": true,
        "internalType": "bytes32",
        "name": "saleHash",
        "type": "bytes32"
      },
      {
        "indexed": true,
        "internalType": "bytes32",
        "name": "merchantIdHash",
        "type": "bytes32"
      },
      {
        "indexed": false,
        "internalType": "bytes32",
        "name": "peyTxHash",
        "type": "bytes32"
      },
      {
        "indexed": false,
        "internalType": "uint64",
        "name": "paidAt",
        "type": "uint64"
      }
    ],
    "name": "ReceiptAnchored",
    "type": "event"
  },
  {
    "anonymous": false,
    "inputs": [
      {
        "indexed": true,
        "internalType": "address",
        "name": "previousRelayer",
        "type": "address"
      },
      {
        "indexed": true,
        "internalType": "address",
        "name": "newRelayer",
        "type": "address"
      }
    ],
    "name": "RelayerChanged",
    "type": "event"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "saleHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "peyTxHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "merchantIdHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "amountCommitment",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "otpCommitment",
        "type": "bytes32"
      },
      {
        "internalType": "uint64",
        "name": "paidAt",
        "type": "uint64"
      }
    ],
    "name": "anchorReceipt",
    "outputs": [],
    "stateMutability": "nonpayable",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "saleHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "otpRevealHash",
        "type": "bytes32"
      }
    ],
    "name": "confirmDelivery",
    "outputs": [],
    "stateMutability": "nonpayable",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "merchantIdHash",
        "type": "bytes32"
      }
    ],
    "name": "getMerchantStats",
    "outputs": [
      {
        "components": [
          {
            "internalType": "uint64",
            "name": "verifiedPayments",
            "type": "uint64"
          },
          {
            "internalType": "uint64",
            "name": "verifiedDeliveries",
            "type": "uint64"
          }
        ],
        "internalType": "struct TequioRegistry.MerchantStats",
        "name": "",
        "type": "tuple"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "saleHash",
        "type": "bytes32"
      }
    ],
    "name": "getReceipt",
    "outputs": [
      {
        "components": [
          {
            "internalType": "bytes32",
            "name": "peyTxHash",
            "type": "bytes32"
          },
          {
            "internalType": "bytes32",
            "name": "merchantIdHash",
            "type": "bytes32"
          },
          {
            "internalType": "bytes32",
            "name": "amountCommitment",
            "type": "bytes32"
          },
          {
            "internalType": "bytes32",
            "name": "otpCommitment",
            "type": "bytes32"
          },
          {
            "internalType": "uint64",
            "name": "paidAt",
            "type": "uint64"
          },
          {
            "internalType": "uint64",
            "name": "deliveredAt",
            "type": "uint64"
          },
          {
            "internalType": "enum TequioRegistry.ReceiptStatus",
            "name": "status",
            "type": "uint8"
          }
        ],
        "internalType": "struct TequioRegistry.Receipt",
        "name": "",
        "type": "tuple"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "",
        "type": "bytes32"
      }
    ],
    "name": "merchantStats",
    "outputs": [
      {
        "internalType": "uint64",
        "name": "verifiedPayments",
        "type": "uint64"
      },
      {
        "internalType": "uint64",
        "name": "verifiedDeliveries",
        "type": "uint64"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [],
    "name": "owner",
    "outputs": [
      {
        "internalType": "address",
        "name": "",
        "type": "address"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "bytes32",
        "name": "",
        "type": "bytes32"
      }
    ],
    "name": "receipts",
    "outputs": [
      {
        "internalType": "bytes32",
        "name": "peyTxHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "merchantIdHash",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "amountCommitment",
        "type": "bytes32"
      },
      {
        "internalType": "bytes32",
        "name": "otpCommitment",
        "type": "bytes32"
      },
      {
        "internalType": "uint64",
        "name": "paidAt",
        "type": "uint64"
      },
      {
        "internalType": "uint64",
        "name": "deliveredAt",
        "type": "uint64"
      },
      {
        "internalType": "enum TequioRegistry.ReceiptStatus",
        "name": "status",
        "type": "uint8"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [],
    "name": "relayer",
    "outputs": [
      {
        "internalType": "address",
        "name": "",
        "type": "address"
      }
    ],
    "stateMutability": "view",
    "type": "function"
  },
  {
    "inputs": [
      {
        "internalType": "address",
        "name": "newRelayer",
        "type": "address"
      }
    ],
    "name": "setRelayer",
    "outputs": [],
    "stateMutability": "nonpayable",
    "type": "function"
  }
] as const;
