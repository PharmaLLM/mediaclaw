import { useState, useEffect } from 'react';
import { Package, AlertTriangle, ShoppingCart, BarChart3, Plus, Pill } from 'lucide-react';
import { useAppStore } from '../store';
import { pharmacyAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { PageHeading } from '../editorial/Workspace';
import type { PharmacyInventory, PurchaseOrder } from '../types';

export default function PharmacyPage() {
  const { activeTabs, setActiveTab, addToast } = useAppStore();
  const activeTab = activeTabs['pharmacy'] || 'inventory';
  const [inventory, setInventory] = useState<PharmacyInventory[]>([]);
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>([]);
  const [stats, setStats] = useState({ total_inventory_items: 0, low_stock_count: 0, pending_orders: 0, total_forecast_value: 0 });
  const [showNewInventory, setShowNewInventory] = useState(false);
  const [showNewOrder, setShowNewOrder] = useState(false);
  const [newInventory, setNewInventory] = useState({ drugName: '', specification: '', quantity: 0, pharmacy: '', reorderPoint: 10 });
  const [newOrder, setNewOrder] = useState({ drugName: '', quantity: 0, supplier: '', unitCost: 0 });

  useEffect(() => {
    Promise.all([
      pharmacyAPI.getInventory().catch(() => []),
      pharmacyAPI.getPurchaseOrders().catch(() => []),
      pharmacyAPI.getStats().catch(() => ({ total_inventory_items: 0, low_stock_count: 0, pending_orders: 0, total_forecast_value: 0 })),
    ]).then(([inv, po, st]) => {
      setInventory(inv);
      setPurchaseOrders(po);
      setStats(st);
    });
  }, []);

  const handleAddInventory = () => {
    if (!newInventory.drugName.trim()) return;
    pharmacyAPI.addInventory(newInventory.drugName, newInventory.specification, newInventory.quantity, newInventory.pharmacy, newInventory.reorderPoint).then(() => {
      setNewInventory({ drugName: '', specification: '', quantity: 0, pharmacy: '', reorderPoint: 10 });
      setShowNewInventory(false);
      pharmacyAPI.getInventory().then(setInventory);
      addToast({ type: 'action', title: '药品库存已添加', message: `${newInventory.drugName} 库存已更新` });
    }).catch(() => setShowNewInventory(false));
  };

  const handleCreateOrder = () => {
    if (!newOrder.drugName.trim()) return;
    pharmacyAPI.createPurchaseOrder(newOrder.drugName, newOrder.quantity, newOrder.supplier, newOrder.unitCost).then(() => {
      setNewOrder({ drugName: '', quantity: 0, supplier: '', unitCost: 0 });
      setShowNewOrder(false);
      pharmacyAPI.getPurchaseOrders().then(setPurchaseOrders);
      addToast({ type: 'action', title: '采购单已创建', message: `${newOrder.drugName} 采购单已提交` });
    }).catch(() => setShowNewOrder(false));
  };

  const tabs = [
    { id: 'inventory', label: '药品库存', icon: Pill },
    { id: 'forecasts', label: '需求预测', icon: BarChart3 },
    { id: 'purchase', label: '采购管理', icon: ShoppingCart },
  ];

  const lowStockItems = inventory.filter((item) => item.quantity <= item.reorder_point);

  return (
    <div className="space-y-4">
      <PageHeading title="药房运营" description="跟踪药品库存、需求预测和采购补货。" />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="药品种类" value={stats.total_inventory_items || inventory.length} icon={Package} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="低库存预警" value={stats.low_stock_count || lowStockItems.length} icon={AlertTriangle} color="text-alert-600" bgColor="bg-alert-50" />
        <StatCard title="待处理采购" value={stats.pending_orders || purchaseOrders.filter((o) => o.status === 'pending').length} icon={ShoppingCart} color="text-warning-600" bgColor="bg-warning-50" />
        <StatCard title="预计需求量" value={stats.total_forecast_value || 0} icon={BarChart3} color="text-health-600" bgColor="bg-health-50" />
      </div>

      {lowStockItems.length > 0 && (
        <div className="animate-fadeIn bg-alert-50 border border-alert-500/20 rounded-xl p-4 flex items-center gap-3">
          <AlertTriangle size={20} className="text-alert-600 flex-shrink-0" />
          <div>
            <p className="text-sm font-semibold text-danger-700">药品库存预警</p>
            <p className="text-xs text-slate-500">{lowStockItems.length} 个药品库存低于安全线</p>
          </div>
        </div>
      )}

      <div className="bg-white backdrop-blur rounded-xl border border-slate-200">
        <div className="flex flex-wrap border-b border-slate-200">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab('pharmacy', tab.id)}
              className={`flex items-center gap-2 px-4 py-3 text-sm font-medium transition-colors ${activeTab === tab.id ? 'text-medical-600 border-b-2 border-medical-500' : 'text-slate-500 hover:text-slate-800'}`}
            >
              <tab.icon size={16} />
              {tab.label}
            </button>
          ))}
        </div>

        <div className="p-4">
          {activeTab === 'inventory' && (
            <div className="space-y-4">
              {showNewInventory && (
                <div className="animate-fadeIn p-4 bg-slate-50 rounded-lg space-y-2">
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
                    <input type="text" value={newInventory.drugName} onChange={(e) => setNewInventory({ ...newInventory, drugName: e.target.value })} placeholder="药品名称" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="text" value={newInventory.specification} onChange={(e) => setNewInventory({ ...newInventory, specification: e.target.value })} placeholder="规格" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="number" value={newInventory.quantity || ''} onChange={(e) => setNewInventory({ ...newInventory, quantity: parseInt(e.target.value) || 0 })} placeholder="数量" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="text" value={newInventory.pharmacy} onChange={(e) => setNewInventory({ ...newInventory, pharmacy: e.target.value })} placeholder="药房" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <div className="flex gap-2">
                      <button onClick={() => setShowNewInventory(false)} className="px-3 py-2 text-sm text-slate-700 hover:text-slate-800 transition-colors">取消</button>
                      <button onClick={handleAddInventory} className="px-3 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">添加</button>
                    </div>
                  </div>
                </div>
              )}
              <button onClick={() => setShowNewInventory(!showNewInventory)} className="flex items-center gap-1 px-3 py-1.5 bg-alert-50 text-alert-600 text-xs font-medium rounded-lg hover:bg-danger-500/20 transition-colors">
                <Plus size={14} /> 添加药品
              </button>
              {inventory.length === 0 ? (
                <EmptyState title="暂无药品库存" description="添加药品开始管理库存" actionLabel="添加药品" onAction={() => setShowNewInventory(true)} />
              ) : (
                <div className="divide-y divide-slate-100">
                  {inventory.map((item) => (
                    <div key={item.id} className={`p-4 flex items-center justify-between hover:bg-slate-100 transition-colors ${item.status === 'low_stock' ? 'bg-warning-500/5' : item.status === 'out_of_stock' ? 'bg-alert-50' : ''}`}>
                      <div>
                        <p className="text-sm font-medium text-slate-900">{item.drug_name}</p>
                        <p className="text-xs text-slate-500">{item.specification} · {item.pharmacy}</p>
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <p className="text-sm font-semibold text-slate-900">{item.quantity} 盒</p>
                          <p className="text-xs text-slate-400">安全线: {item.reorder_point}</p>
                        </div>
                        <StatusBadge status={item.status} variant="inventory" />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'forecasts' && (
            <div className="space-y-4">
              <EmptyState title="需求预测" description="积累销售数据后将自动生成药品需求预测" />
            </div>
          )}

          {activeTab === 'purchase' && (
            <div className="space-y-4">
              {showNewOrder && (
                <div className="animate-fadeIn p-4 bg-slate-50 rounded-lg space-y-2">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                    <input type="text" value={newOrder.drugName} onChange={(e) => setNewOrder({ ...newOrder, drugName: e.target.value })} placeholder="药品名称" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="number" value={newOrder.quantity || ''} onChange={(e) => setNewOrder({ ...newOrder, quantity: parseInt(e.target.value) || 0 })} placeholder="数量" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="text" value={newOrder.supplier} onChange={(e) => setNewOrder({ ...newOrder, supplier: e.target.value })} placeholder="供应商" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                    <input type="number" value={newOrder.unitCost || ''} onChange={(e) => setNewOrder({ ...newOrder, unitCost: parseFloat(e.target.value) || 0 })} placeholder="单价" className="px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30" />
                  </div>
                  <div className="flex justify-end gap-2">
                    <button onClick={() => setShowNewOrder(false)} className="px-3 py-2 text-sm text-slate-700 hover:text-slate-800 transition-colors">取消</button>
                    <button onClick={handleCreateOrder} className="px-3 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors">创建</button>
                  </div>
                </div>
              )}
              <button onClick={() => setShowNewOrder(!showNewOrder)} className="flex items-center gap-1 px-3 py-1.5 bg-alert-50 text-alert-600 text-xs font-medium rounded-lg hover:bg-danger-500/20 transition-colors">
                <Plus size={14} /> 创建采购单
              </button>
              {purchaseOrders.length === 0 ? (
                <EmptyState title="暂无采购单" description="创建药品采购单进行补货" actionLabel="创建采购单" onAction={() => setShowNewOrder(true)} />
              ) : (
                <div className="divide-y divide-slate-100">
                  {purchaseOrders.map((order) => (
                    <div key={order.id} className="p-4 flex items-center justify-between hover:bg-slate-100 transition-colors">
                      <div>
                        <p className="text-sm font-medium text-slate-900">{order.drug_name}</p>
                        <p className="text-xs text-slate-500">供应商: {order.supplier}</p>
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <p className="text-sm font-semibold text-slate-900">{order.quantity} 盒</p>
                          <p className="text-xs text-slate-400">总价 ¥{((order.quantity || 0) * (order.unit_cost || 0)).toFixed(2)}</p>
                        </div>
                        <StatusBadge status={order.status} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
