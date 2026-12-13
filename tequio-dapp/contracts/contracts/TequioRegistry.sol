// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title TequioRegistry
/// @notice Huellas verificables de recibos CoDi y entregas. Nunca guarda montos, CLABEs ni datos personales.
/// @dev Firma congelada en docs/research/05 §5. Solo el relayer del backend escribe; el gas lo paga Tequio.
contract TequioRegistry {
    enum ReceiptStatus { NONE, PAID, DELIVERED }

    struct Receipt {
        bytes32 peyTxHash;
        bytes32 merchantIdHash;
        bytes32 amountCommitment; // keccak256(abi.encodePacked(uint256 amountCents, bytes32 salt))
        bytes32 otpCommitment;    // keccak256(abi.encodePacked(otpRevealHash)); otpRevealHash = keccak256(abi.encodePacked(saleHash, otp))
        uint64 paidAt;
        uint64 deliveredAt;
        ReceiptStatus status;
    }

    struct MerchantStats {
        uint64 verifiedPayments;
        uint64 verifiedDeliveries;
    }

    address public owner;
    address public relayer;
    mapping(bytes32 => Receipt) public receipts;
    mapping(bytes32 => MerchantStats) public merchantStats;

    event ReceiptAnchored(bytes32 indexed saleHash, bytes32 indexed merchantIdHash, bytes32 peyTxHash, uint64 paidAt);
    event DeliveryConfirmed(bytes32 indexed saleHash, bytes32 indexed merchantIdHash, uint64 deliveredAt);
    event RelayerChanged(address indexed previousRelayer, address indexed newRelayer);

    error NotOwner();
    error NotRelayer();
    error InvalidInput();
    error AlreadyAnchored();
    error NotPaid();
    error DeliveryNotRequired();
    error InvalidOtp();

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    modifier onlyRelayer() {
        if (msg.sender != relayer) revert NotRelayer();
        _;
    }

    constructor(address initialRelayer) {
        owner = msg.sender;
        relayer = initialRelayer == address(0) ? msg.sender : initialRelayer;
        emit RelayerChanged(address(0), relayer);
    }

    function setRelayer(address newRelayer) external onlyOwner {
        if (newRelayer == address(0)) revert InvalidInput();
        emit RelayerChanged(relayer, newRelayer);
        relayer = newRelayer;
    }

    function anchorReceipt(
        bytes32 saleHash,
        bytes32 peyTxHash,
        bytes32 merchantIdHash,
        bytes32 amountCommitment,
        bytes32 otpCommitment,
        uint64 paidAt
    ) external onlyRelayer {
        if (saleHash == bytes32(0) || peyTxHash == bytes32(0) || merchantIdHash == bytes32(0) || paidAt == 0) {
            revert InvalidInput();
        }
        Receipt storage r = receipts[saleHash];
        if (r.status != ReceiptStatus.NONE) revert AlreadyAnchored();

        r.peyTxHash = peyTxHash;
        r.merchantIdHash = merchantIdHash;
        r.amountCommitment = amountCommitment;
        r.otpCommitment = otpCommitment;
        r.paidAt = paidAt;
        r.status = ReceiptStatus.PAID;
        merchantStats[merchantIdHash].verifiedPayments += 1;

        emit ReceiptAnchored(saleHash, merchantIdHash, peyTxHash, paidAt);
    }

    function confirmDelivery(bytes32 saleHash, bytes32 otpRevealHash) external onlyRelayer {
        Receipt storage r = receipts[saleHash];
        if (r.status != ReceiptStatus.PAID) revert NotPaid();
        if (r.otpCommitment == bytes32(0)) revert DeliveryNotRequired();
        if (keccak256(abi.encodePacked(otpRevealHash)) != r.otpCommitment) revert InvalidOtp();

        r.deliveredAt = uint64(block.timestamp);
        r.status = ReceiptStatus.DELIVERED;
        merchantStats[r.merchantIdHash].verifiedDeliveries += 1;

        emit DeliveryConfirmed(saleHash, r.merchantIdHash, r.deliveredAt);
    }

    function getReceipt(bytes32 saleHash) external view returns (Receipt memory) {
        return receipts[saleHash];
    }

    function getMerchantStats(bytes32 merchantIdHash) external view returns (MerchantStats memory) {
        return merchantStats[merchantIdHash];
    }
}
