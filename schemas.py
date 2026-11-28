from typing import List, Optional
from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str = Field(..., description="Item or service description")
    hsn_sac: Optional[str] = Field(None, description="HSN or SAC code if present")
    quantity: float = Field(..., description="Quantity ordered")
    unit_price: float = Field(..., description="Price per unit")
    tax_rate: Optional[float] = Field(0.0, description="Tax percentage (e.g., 18.0)")
    line_total: float = Field(..., description="Total for this line item")


class POData(BaseModel):
    po_number: str = Field(..., description="Purchase Order number")
    po_date: Optional[str] = Field(None, description="PO date in YYYY-MM-DD format")
    vendor_name: str = Field(..., description="Supplier or vendor name")
    vendor_gstin: Optional[str] = Field(None, description="Vendor GSTIN if present")
    buyer_name: Optional[str] = Field(None, description="Buyer / company name")
    currency: str = Field("INR", description="Currency code, e.g., INR, USD")
    subtotal: float = Field(..., description="Total before tax")
    tax_amount: float = Field(0.0, description="Total tax amount")
    grand_total: float = Field(..., description="Final payable total")
    line_items: List[LineItem] = Field(default_factory=list)


def validate_po_math(po: POData, tolerance: float = 1.0) -> Optional[str]:
    """Returns an error string if the PO math doesn't add up, otherwise None."""
    if not po.line_items:
        return "No line items extracted."

    calc_subtotal = round(sum(item.line_total for item in po.line_items), 2)
    if abs(calc_subtotal - po.subtotal) > tolerance:
        return (
            f"Subtotal mismatch: line items sum to {calc_subtotal}, "
            f"but extracted subtotal is {po.subtotal}."
        )

    calc_grand = round(po.subtotal + po.tax_amount, 2)
    if abs(calc_grand - po.grand_total) > tolerance:
        return (
            f"Grand total mismatch: subtotal ({po.subtotal}) + tax ({po.tax_amount}) "
            f"= {calc_grand}, but extracted grand_total is {po.grand_total}."
        )

    return None