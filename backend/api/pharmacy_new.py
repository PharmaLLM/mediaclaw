from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

router = APIRouter()


class InventoryItemCreate(BaseModel):
    name: str = Field(..., min_length=1, description="药品名称")
    category: str = Field(..., min_length=1, description="药品分类")
    manufacturer: str = Field(default="", description="生产厂家")
    specification: str = Field(default="", description="规格")
    unit: str = Field(default="", description="单位")
    price: float = Field(default=0, ge=0, description="单价")
    stock: int = Field(default=0, ge=0, description="库存数量")
    min_stock: int = Field(default=0, ge=0, description="最低库存警戒线")
    expiry_date: str = Field(default="", description="有效期")
    batch_number: str = Field(default="", description="批号")


class PurchaseOrderCreate(BaseModel):
    supplier: str = Field(..., min_length=1, description="供应商名称")
    items: List[dict] = Field(..., min_length=1, description="采购项目列表")
    total_amount: float = Field(default=0, ge=0, description="总金额")
    expected_date: str = Field(default="", description="预计到货日期")
    notes: str = Field(default="", description="备注")


@router.get("/api/pharmacy/inventory")
async def get_inventory(limit: int = Query(default=50)):
    return {"success": True, "data": []}


@router.get("/api/pharmacy/inventory/alerts")
async def get_low_stock_alerts():
    return {"success": True, "data": []}


@router.post("/api/pharmacy/inventory")
async def add_inventory(item: InventoryItemCreate):
    return {"success": True, "data": {"id": 1}}


@router.get("/api/pharmacy/stats")
async def get_pharmacy_stats():
    return {
        "success": True,
        "data": {
            "total_inventory_items": 0,
            "low_stock_count": 0,
            "pending_orders": 0,
            "total_forecast_value": 0,
        },
    }


@router.post("/api/pharmacy/purchase-order")
async def create_purchase_order(order: PurchaseOrderCreate):
    return {"success": True, "data": {"id": 1}}


@router.get("/api/pharmacy/purchase-orders")
async def get_purchase_orders():
    return {"success": True, "data": []}
