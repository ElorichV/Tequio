const { expect } = require("chai");
const { ethers } = require("hardhat");

const h = (s) => ethers.keccak256(ethers.toUtf8Bytes(s));

describe("TequioRegistry", function () {
  let registry, owner, relayer, stranger;
  const saleHash = h("POS:01JTEST");
  const peyTxHash = h("tx-1");
  const merchant = h("tequio:account:puesto-rosa-01");
  const salt = ethers.hexlify(ethers.randomBytes(32));
  const amountCommitment = ethers.solidityPackedKeccak256(["uint256", "bytes32"], [1, salt]);
  const otpReveal = ethers.solidityPackedKeccak256(["bytes32", "string"], [saleHash, "482193"]);
  const otpCommitment = ethers.solidityPackedKeccak256(["bytes32"], [otpReveal]);

  beforeEach(async () => {
    [owner, relayer, stranger] = await ethers.getSigners();
    registry = await ethers.deployContract("TequioRegistry", [relayer.address]);
  });

  it("solo el relayer ancla recibos", async () => {
    await expect(registry.connect(stranger).anchorReceipt(saleHash, peyTxHash, merchant, amountCommitment, otpCommitment, 1))
      .to.be.revertedWithCustomError(registry, "NotRelayer");
  });

  it("ancla una vez, cuenta reputación y no guarda montos", async () => {
    await expect(registry.connect(relayer).anchorReceipt(saleHash, peyTxHash, merchant, amountCommitment, otpCommitment, 1700000000))
      .to.emit(registry, "ReceiptAnchored").withArgs(saleHash, merchant, peyTxHash, 1700000000);
    const r = await registry.getReceipt(saleHash);
    expect(r.status).to.equal(1n);
    expect(r.amountCommitment).to.equal(amountCommitment);
    expect((await registry.getMerchantStats(merchant)).verifiedPayments).to.equal(1n);
    await expect(registry.connect(relayer).anchorReceipt(saleHash, peyTxHash, merchant, amountCommitment, otpCommitment, 1))
      .to.be.revertedWithCustomError(registry, "AlreadyAnchored");
  });

  it("rechaza datos vacíos", async () => {
    await expect(registry.connect(relayer).anchorReceipt(ethers.ZeroHash, peyTxHash, merchant, amountCommitment, otpCommitment, 1))
      .to.be.revertedWithCustomError(registry, "InvalidInput");
  });

  it("confirma entrega solo con el OTP correcto", async () => {
    await registry.connect(relayer).anchorReceipt(saleHash, peyTxHash, merchant, amountCommitment, otpCommitment, 1);
    await expect(registry.connect(relayer).confirmDelivery(saleHash, h("otro")))
      .to.be.revertedWithCustomError(registry, "InvalidOtp");
    await expect(registry.connect(relayer).confirmDelivery(saleHash, otpReveal)).to.emit(registry, "DeliveryConfirmed");
    expect((await registry.getReceipt(saleHash)).status).to.equal(2n);
    expect((await registry.getMerchantStats(merchant)).verifiedDeliveries).to.equal(1n);
    await expect(registry.connect(relayer).confirmDelivery(saleHash, otpReveal))
      .to.be.revertedWithCustomError(registry, "NotPaid");
  });

  it("no confirma entrega de recibos sin OTP ni de ventas no pagadas", async () => {
    await expect(registry.connect(relayer).confirmDelivery(saleHash, otpReveal)).to.be.revertedWithCustomError(registry, "NotPaid");
    await registry.connect(relayer).anchorReceipt(saleHash, peyTxHash, merchant, amountCommitment, ethers.ZeroHash, 1);
    await expect(registry.connect(relayer).confirmDelivery(saleHash, otpReveal))
      .to.be.revertedWithCustomError(registry, "DeliveryNotRequired");
  });

  it("solo el dueño cambia el relayer", async () => {
    await expect(registry.connect(stranger).setRelayer(stranger.address)).to.be.revertedWithCustomError(registry, "NotOwner");
    await expect(registry.setRelayer(stranger.address)).to.emit(registry, "RelayerChanged");
    expect(await registry.relayer()).to.equal(stranger.address);
  });

  it("coincide con las huellas que calcula el backend en Python", async () => {
    // Vectores generados con tequio/keccak.py y tequio/relayer.py.
    const sh = h("POS:01JTEST");
    expect(sh).to.equal("0xd7d1454aa655c77dfbab6f0edfc5fd4062ef429665d351838a67fa9874d424a9");
    expect(ethers.solidityPackedKeccak256(["uint256", "bytes32"], [1, "0x" + "ab".repeat(32)]))
      .to.equal("0x2a43c3ecb15687fc0db5d102f7326305ecd622ed8f585bd19997f6e36ba72674");
    const reveal = ethers.solidityPackedKeccak256(["bytes32", "string"], [sh, "482193"]);
    expect(reveal).to.equal("0xd6698350bed3ac2155ecad4d02a400af26552bd02ff39cf1d652ecbe43dfc393");
    expect(ethers.solidityPackedKeccak256(["bytes32"], [reveal]))
      .to.equal("0x286dee37de11928455e0a9ffc89364b2839d547e603d1b028b285081d9b08381");
    expect(registry.interface.getFunction("anchorReceipt").selector).to.equal("0x522bf191");
    expect(registry.interface.getFunction("confirmDelivery").selector).to.equal("0x035040d0");
  });
});
