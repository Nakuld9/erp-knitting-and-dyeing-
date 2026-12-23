"""Model registry.

Importing this package registers every ORM model on ``Base.metadata`` so that
``Base.metadata.create_all`` and Alembic autogeneration see the full schema.
"""
from app.models.base import Base  # noqa: F401
from app.models.core import (  # noqa: F401
    Branch,
    Company,
    Department,
    Employee,
    Permission,
    Role,
    User,
    role_permissions,
    user_roles,
)
from app.models.masters import (  # noqa: F401
    BankAccount,
    Chemical,
    ChemicalCategory,
    ChemicalLot,
    CostCentre,
    Customer,
    FabricType,
    Machine,
    PaymentTerm,
    Recipe,
    RecipeMaterial,
    RecipeVersion,
    ShadeCode,
    Supplier,
    TaxCode,
    UnitOfMeasure,
    Warehouse,
    YarnMaster,
    YarnLot,
)
from app.models.accounting import (  # noqa: F401
    AccountingPeriod,
    AccountType,
    ChartOfAccount,
    JournalLine,
    PostingRule,
    Voucher,
    VoucherStatus,
    VoucherType,
)
from app.models.audit import AuditLog, DocumentSequence  # noqa: F401
from app.models.posting_gate import AccountingPostingGate  # noqa: F401
from app.models.branding import CompanyBranding  # noqa: F401
from app.models.genealogy import RollGenealogyEdge  # noqa: F401
from app.models.printing import PrintedDocument  # noqa: F401
from app.models.trading import (  # noqa: F401
    TradingFabricItem,
    TradingGRN,
    TradingGRNLine,
    TradingGRNSource,
    TradingGRNStatus,
    TradingPOStatus,
    TradingPurchaseOrder,
    TradingPurchaseOrderLine,
    TradingSOStatus,
    TradingSalesOrder,
    TradingSalesOrderLine,
    TradingDispatch,
    TradingDispatchLine,
    TradingDispatchStatus,
    TradingDispatchFifoAllocation,
    TradingAllocationStatus,
    TradingDispatchInvoiceAllocation,
)
from app.models.trading_returns import (  # noqa: F401
    PurchaseReturnReason,
    SalesReturnDisposition,
    TradingPurchaseReturn,
    TradingPurchaseReturnFifoAllocation,
    TradingPurchaseReturnLine,
    TradingReturnStatus,
    TradingSalesReturn,
    TradingSalesReturnLine,
)
from app.models.yarn_sales import (  # noqa: F401
    YarnSOStatus,
    YarnSalesOrder,
    YarnSalesOrderLine,
    YarnDispatchStatus,
    YarnSalesDispatch,
    YarnSalesDispatchLine,
    YarnSalesDispatchFifoAllocation,
    YarnAllocationStatus,
    YarnDispatchInvoiceAllocation,
)
from app.models.opening import (  # noqa: F401
    OpeningBatch,
    OpeningBatchStatus,
    OpeningBatchType,
)
from app.models.opening_stock import (  # noqa: F401
    OpeningImportFile,
    OpeningLineType,
    OpeningLineValidation,
    OpeningLotPolicy,
    OpeningStockLine,
)
from app.models.opening_roll import (  # noqa: F401
    OpeningRollKind,
    OpeningRollLine,
    OpeningRollRegistration,
)
from app.models.opening_custody import (  # noqa: F401
    OpeningCustodyKind,
    OpeningCustodyLine,
    OpeningCustodyRegistration,
    OpeningCustodyType,
)
from app.models.opening_financial import (  # noqa: F401
    ApKind,
    ArKind,
    CaDecisionStatus,
    FinancialLineType,
    FinancialPostingState,
    OpeningApLine,
    OpeningArLine,
    OpeningBankLine,
    OpeningCaDecision,
    OpeningFixedAssetLine,
    OpeningGLLine,
    OpeningStatutoryLine,
)
from app.models.opening_reconciliation import (  # noqa: F401
    ALLOWED_TRANSITIONS,
    DiscrepancyStatus,
    OpeningDiscrepancy,
    OpeningReconciliationRun,
    ReconStatus,
    ReconType,
)
from app.models.opening_cutover import (  # noqa: F401
    CutoverEventType,
    CutoverStatus,
    OpeningCutover,
    OpeningCutoverEvent,
    OpeningCutoverSnapshot,
)
from app.models.gst_itc import (  # noqa: F401
    CrossAdjStatus,
    GstCrossAdjustment,
    GstElectronicLedgerBalance,
    GstImportSource,
    GstImportStatus,
    GstPolicyVersion,
    GstPortalDocument,
    GstReturnImport,
    GstReturnType,
    ItcAction,
    ItcInvoiceStatus,
    ItcReconciliationMatch,
    ItcReconciliationRun,
    ItcReversalReclaim,
    ItcStatus,
    ItcStatusHistory,
    MatchResolution,
    MatchType,
    PolicyStatus,
    PortalDocCategory,
    PortalDocType,
)
from app.models.hybrid import (  # noqa: F401
    Process,
    ProcessMode,
    WarehouseCategory,
    WorkMode,
)
from app.models.inventory import (  # noqa: F401
    InventoryTransaction,
    ItemType,
    MoveDirection,
    StockCount,
    StockLayer,
    StockTransfer,
)
from app.models.commercial import (  # noqa: F401
    DocStatus,
    GoodsReceiptNote,
    GRNLine,
    PurchaseOrder,
    PurchaseOrderLine,
    SalesInvoice,
    SalesInvoiceLine,
    SalesOrder,
    SalesOrderLine,
)
from app.models.manufacturing import (  # noqa: F401
    BatchStatus,
    DyeBatch,
    DyeBath,
    FabricRoll,
    KnittingProduction,
    LabDip,
    RollKind,
    dye_batch_rolls,
)
from app.models.dyeing_cost import (  # noqa: F401
    DyeingInput,
    DyeingJob,
    DyeingMode,
    DyeingOutput,
    DyeingStatus,
)
from app.models.fabric_bom import (  # noqa: F401
    BomStatus,
    FabricBom,
    FabricBomFinishing,
    FabricBomKnitting,
    FabricBomVersion,
    FabricBomYarn,
    ProductionConsumption,
    ProductionOrder,
    ProductionOrderStatus,
    ProductionReservation,
    ProductionStage,
    ReservationStatus,
)
from app.models.dispensing import (  # noqa: F401
    DispensingCorrection,
    DispensingDevice,
    DispensingTransaction,
    DosingStatus,
    IntegrationEvent,
)
from app.models.assets import (  # noqa: F401
    AssetStatus,
    DepMethod,
    DepreciationEntry,
    DepreciationRun,
    FixedAsset,
)
from app.models.payroll import (  # noqa: F401
    Payslip,
    PayrollRun,
    PayrollStatus,
    SalaryStructure,
)
from app.models.overhead import (  # noqa: F401
    AllocationBasis,
    OverheadAllocationLine,
    OverheadAllocationRun,
    OverheadPool,
)
from app.models.approvals import (  # noqa: F401
    ApprovalAction,
    ApprovalEvent,
    ApprovalRequest,
    ApprovalRule,
    ApprovalStatus,
    PaymentApproval,
    PaymentStatus,
    PendingVoucher,
    PendingVoucherStatus,
)
from app.models.notifications import Attachment, Notification  # noqa: F401
from app.models.einvoice import EInvoice, EInvoiceStatus  # noqa: F401
from app.models.stores import StoreCategory, StoreItem  # noqa: F401
from app.models.jobwork import (  # noqa: F401
    JobWork,
    JobWorkBill,
    JobWorkBillLine,
    JobWorkBillingPolicy,
    JobWorkBillStatus,
    JobWorkBillType,
    JobWorkDirection,
    JobWorkInspection,
    JobWorkIssue,
    JobWorkIssueStatus,
    JobWorkProcess,
    JobWorkReceipt,
    JobWorkStatus,
    JobWorkTdsRate,
)
from app.models.ewaybill import EWayBill, EWayBillStatus  # noqa: F401
from app.models.banking import BankReconciliation, BankStatementLine  # noqa: F401
from app.models.quality import (  # noqa: F401
    ComplaintStatus,
    CustomerComplaint,
    FinishingProcess,
    FinishingTransaction,
    InspectionResult,
    QualityInspection,
)
from app.models.hardware import (  # noqa: F401
    KnittingMachineLog,
    MachineStatus,
    ScaleReading,
    WeighingScale,
)
from app.models.tenancy import (  # noqa: F401
    CompanyDatabase,
    ConsolidationElimination,
    GSTRegistration,
    IntercompanyAccountMapping,
    IntercompanyTxn,
    IntercompanyTxnStatus,
    Organization,
    UserCompanyMembership,
    UserFactoryMembership,
)
from app.models.transfers import FactoryStockTransfer, TransferStatus  # noqa: F401

# Registering the guard activates the immutable-ledger Session listeners.
from app.core import ledger_guard  # noqa: E402,F401

__all__ = ["Base"]
