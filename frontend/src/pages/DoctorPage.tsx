import { useEffectEvent, useState, useEffect } from 'react';
import {
  Users, Building2, Mail, Phone, MapPin, Tag, Search,
  Filter, Plus, TrendingUp, MessageSquare, X,
  Clock, Target, UserPlus,
} from 'lucide-react';
import { useAppStore } from '../store';
import { doctorAPI } from '../services/api';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import { PageHeading } from '../editorial/Workspace';
import type { DoctorProfile, DoctorCommunication, DoctorCampaign, DoctorStats } from '../types';

export default function DoctorPage() {
  const addToast = useAppStore(s => s.addToast);
  const [activeTab, setActiveTab] = useState<'profiles' | 'communications' | 'campaigns'>('profiles');
  const [profiles, setProfiles] = useState<DoctorProfile[]>([]);
  const [stats, setStats] = useState<DoctorStats>({} as DoctorStats);
  const [communications, setCommunications] = useState<DoctorCommunication[]>([]);
  const [campaigns, setCampaigns] = useState<DoctorCampaign[]>([]);
  const [searchKeyword, setSearchKeyword] = useState('');
  const [filterDepartment, setFilterDepartment] = useState('');
  const [filterCity, setFilterCity] = useState('');
  const [departments, setDepartments] = useState<string[]>([]);
  const [cities, setCities] = useState<string[]>([]);
  const [selectedDoctor, setSelectedDoctor] = useState<DoctorProfile | null>(null);
  const [showAddDoctor, setShowAddDoctor] = useState(false);
  const [showAddCommunication, setShowAddCommunication] = useState(false);
  const [showCreateCampaign, setShowCreateCampaign] = useState(false);

  const fetchData = () => doctorAPI.getStats().then(async statsData => {
      setStats(statsData);

      if (activeTab === 'profiles') {
        const [profilesData, depts, cts] = await Promise.all([
          doctorAPI.getProfiles(50, filterDepartment, filterCity, 'all', searchKeyword),
          doctorAPI.getDepartments().catch(() => []),
          doctorAPI.getCities().catch(() => []),
        ]);
        setProfiles(profilesData);
        setDepartments(depts);
        setCities(cts);
      } else if (activeTab === 'communications') {
        const commData = await doctorAPI.getCommunications();
        setCommunications(commData);
      } else if (activeTab === 'campaigns') {
        const campData = await doctorAPI.getCampaigns();
        setCampaigns(campData);
      }
    }).catch(() => {
      addToast({ type: 'alert', title: '操作失败', message: '请稍后重试' });
    });

  const loadActiveTab = useEffectEvent(fetchData);
  useEffect(() => {
    void loadActiveTab();
  }, [activeTab]);

  const handleSearch = () => {
    fetchData();
  };

  const channelIcon: Record<string, typeof MessageSquare> = {
    '邮件': Mail,
    '电话': Phone,
    '微信': Users,
    '短信': MessageSquare,
    '拜访': Building2,
  };


  return (
    <div className="space-y-4">
      <div className="page-toolbar">
        <PageHeading title="医生触达" description="管理医生档案、沟通记录与学术推广活动" />
        <div className="flex flex-wrap items-center gap-1 bg-slate-50 border border-slate-200 rounded-lg p-0.5">
          {[
            { key: 'profiles', label: '医生档案', icon: Users },
            { key: 'communications', label: '沟通记录', icon: MessageSquare },
            { key: 'campaigns', label: '推广活动', icon: Target },
          ].map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setActiveTab(key as 'profiles' | 'communications' | 'campaigns')}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors flex items-center gap-1.5 ${
                activeTab === key ? 'bg-medical-600 text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'
              }`}
            >
              <Icon size={14} />{label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard title="医生总数" value={stats.total_profiles ?? 0} icon={Users} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="活跃医生" value={stats.active_doctors ?? 0} icon={UserPlus} color="text-health-600" bgColor="bg-health-50" />
        <StatCard title="沟通记录" value={stats.interactions_count ?? 0} icon={MessageSquare} color="text-medical-600" bgColor="bg-medical-50" />
        <StatCard title="活动响应率" value={`${stats.response_rate ?? 0}%`} icon={TrendingUp} color="text-warning-600" bgColor="bg-warning-50" />
      </div>

      <div>
        {activeTab === 'profiles' && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <div className="flex items-center gap-2 flex-1 min-w-[200px]">
                <Search size={16} className="text-slate-400" />
                <input
                  type="text"
                  value={searchKeyword}
                  onChange={(e) => setSearchKeyword(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                  placeholder="搜索医生姓名、医院或科室..."
                  className="flex-1 px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
                />
              </div>
              <select
                value={filterDepartment}
                onChange={(e) => setFilterDepartment(e.target.value)}
                className="px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              >
                <option value="">所有科室</option>
                {departments.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
              <select
                value={filterCity}
                onChange={(e) => setFilterCity(e.target.value)}
                className="px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              >
                <option value="">所有城市</option>
                {cities.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <button onClick={handleSearch} className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 transition-colors shadow-sm">
                <Filter size={14} className="inline mr-1" />筛选
              </button>
              <button onClick={() => setShowAddDoctor(true)} className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 transition-colors shadow-sm">
                <Plus size={14} className="inline mr-1" />添加医生
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {profiles.length === 0 ? (
                <div className="col-span-full">
                  <EmptyState title="暂无医生档案" description="添加医生档案开始管理医患关系" actionLabel="添加第一个医生" onAction={() => setShowAddDoctor(true)} />
                </div>
              ) : (
                profiles.map((doctor) => (
                  <div
                    key={doctor.id}
                    className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm hover:shadow-md hover:border-medical-200 transition-all cursor-pointer"
                    onClick={() => setSelectedDoctor(doctor)}
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-10 h-10 rounded-full bg-gradient-to-br from-medical-500 to-medical-600 flex items-center justify-center text-white font-bold text-sm flex-shrink-0">
                        {doctor.name.charAt(0)}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900">{doctor.name}</h3>
                          <StatusBadge status={doctor.status === 'active' ? 'active' : 'pending'} />
                        </div>
                        <p className="text-xs text-slate-500">{doctor.title} · {doctor.department}</p>
                        <p className="text-xs text-slate-400">{doctor.hospital}</p>
                      </div>
                    </div>
                    <div className="mt-3 flex items-center gap-3 text-xs text-slate-400">
                      <span className="flex items-center gap-1"><MapPin size={12} />{doctor.city}</span>
                      <span className="flex items-center gap-1"><MessageSquare size={12} />{doctor.contact_count} 次沟通</span>
                      {doctor.last_contact && <span className="flex items-center gap-1"><Clock size={12} />{doctor.last_contact}</span>}
                    </div>
                    {doctor.tags && doctor.tags.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {doctor.tags.map((tag: string) => (
                          <span key={tag} className="px-2 py-0.5 bg-slate-100 text-slate-500 rounded-full text-[10px]">{tag}</span>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {activeTab === 'communications' && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium text-slate-500">最近沟通记录</h3>
              <button onClick={() => setShowAddCommunication(true)} className="px-3 py-1.5 bg-medical-600 text-white text-xs font-medium rounded-lg hover:bg-medical-500 transition-colors shadow-sm">
                <Plus size={14} className="inline mr-1" />记录沟通
              </button>
            </div>
            <div className="space-y-2">
              {communications.length === 0 ? (
                <EmptyState title="暂无沟通记录" description="记录与医生的每次互动，跟踪关系进展" />
              ) : (
                communications.map((comm) => {
                  const ChannelIcon = channelIcon[comm.channel] || MessageSquare;
                  return (
                    <div key={comm.id} className="bg-white rounded-lg border border-slate-200 p-3 shadow-sm">
                      <div className="flex items-center gap-3">
                        <div className="p-2 bg-slate-100 rounded-lg">
                          <ChannelIcon size={16} className="text-slate-500" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-slate-800">{comm.doctor_name}</span>
                            <span className="text-xs text-slate-400">{comm.type}</span>
                          </div>
                          <p className="text-xs text-slate-500 truncate">{comm.content}</p>
                        </div>
                        <div className="text-right flex-shrink-0">
                          <span className="text-xs text-slate-400">{comm.created_at}</span>
                          {comm.follow_up_needed && (
                            <span className="block text-[10px] text-warning-600 mt-0.5">需跟进</span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        )}

        {activeTab === 'campaigns' && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium text-slate-500">推广活动列表</h3>
              <button onClick={() => setShowCreateCampaign(true)} className="px-3 py-1.5 bg-medical-600 text-white text-xs font-medium rounded-lg hover:bg-medical-500 transition-colors shadow-sm">
                <Plus size={14} className="inline mr-1" />创建活动
              </button>
            </div>
            <div className="space-y-2">
              {campaigns.length === 0 ? (
                <EmptyState title="暂无推广活动" description="创建学术推广活动，定向触达目标医生群体" actionLabel="创建第一个活动" onAction={() => setShowCreateCampaign(true)} />
              ) : (
                campaigns.map((camp) => (
                  <div key={camp.id} className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg ${
                        camp.status === 'active' ? 'bg-health-50 text-health-600' :
                        camp.status === 'scheduled' ? 'bg-warning-50 text-warning-600' :
                        'bg-slate-100 text-slate-500'
                      }`}>
                        <Target size={16} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900">{camp.name}</h3>
                          <StatusBadge status={camp.status === 'active' ? 'running' : camp.status === 'scheduled' ? 'scheduled' : 'draft'} />
                        </div>
                        <p className="text-xs text-slate-400">{camp.type} · {camp.channels.join(', ')}</p>
                      </div>
                      <div className="text-right flex-shrink-0">
                        <p className="text-xs text-slate-500">已发送: {camp.sent_count}</p>
                        {camp.sent_count > 0 && (
                          <p className="text-xs text-health-600">响应率: {((camp.response_count / camp.sent_count) * 100).toFixed(0)}%</p>
                        )}
                        <p className="text-[10px] text-slate-400 mt-0.5">{camp.scheduled_date}</p>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {selectedDoctor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm" onClick={() => setSelectedDoctor(null)} role="dialog" aria-modal="true">
          <div
            className="bg-white rounded-xl shadow-elevated border border-slate-200 w-full max-w-md mx-4 overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="font-semibold text-slate-900">医生详情</h3>
              <button onClick={() => setSelectedDoctor(null)} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors" aria-label="关闭">
                <X size={16} />
              </button>
            </div>
            <div className="p-4 space-y-3">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-medical-500 to-medical-600 flex items-center justify-center text-white font-bold text-lg">
                  {selectedDoctor.name.charAt(0)}
                </div>
                <div>
                  <h4 className="text-base font-semibold text-slate-900">{selectedDoctor.name}</h4>
                  <p className="text-sm text-slate-500">{selectedDoctor.title} · {selectedDoctor.department}</p>
                </div>
              </div>
              <div className="space-y-1.5 text-sm">
                <div className="flex items-center gap-2 text-slate-500"><Building2 size={14} className="text-slate-400" /><span>{selectedDoctor.hospital}</span></div>
                <div className="flex items-center gap-2 text-slate-500"><MapPin size={14} className="text-slate-400" /><span>{selectedDoctor.city} · {selectedDoctor.level}</span></div>
                <div className="flex items-center gap-2 text-slate-500"><Tag size={14} className="text-slate-400" /><span>专长: {selectedDoctor.specialty}</span></div>
                {selectedDoctor.phone && <div className="flex items-center gap-2 text-slate-500"><Phone size={14} className="text-slate-400" /><span>{selectedDoctor.phone}</span></div>}
              </div>
              {selectedDoctor.tags && selectedDoctor.tags.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-2 border-t border-slate-100">
                  {selectedDoctor.tags.map((tag: string) => (
                    <span key={tag} className="px-2 py-0.5 bg-medical-50 text-medical-700 rounded-full text-xs">{tag}</span>
                  ))}
                </div>
              )}
              <div className="pt-2 border-t border-slate-100 text-xs text-slate-400 flex items-center justify-between">
                <span>沟通 {selectedDoctor.contact_count} 次</span>
                <span>最近联系: {selectedDoctor.last_contact || '无'}</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {showAddDoctor && <AddDoctorModal onClose={() => setShowAddDoctor(false)} onRefresh={fetchData} />}
      {showAddCommunication && <AddCommunicationModal onClose={() => setShowAddCommunication(false)} onRefresh={fetchData} profiles={profiles} />}
      {showCreateCampaign && <CreateCampaignModal onClose={() => setShowCreateCampaign(false)} onRefresh={fetchData} />}
    </div>
  );
}


function AddDoctorModal({ onClose, onRefresh }: { onClose: () => void; onRefresh: () => void }) {
  const addToast = useAppStore(s => s.addToast);
  const [form, setForm] = useState({ name: '', title: '', hospital: '', department: '', specialty: '', city: '', phone: '', tags: '' });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async () => {
    if (!form.name || !form.hospital) return;
    setSubmitting(true);
    try {
      await doctorAPI.addProfile({
        ...form,
        level: '未知',
        status: 'active',
        tags: form.tags.split(/[,，]/).map((t: string) => t.trim()).filter(Boolean),
      });
      onRefresh();
      onClose();
    } catch {
      addToast({ type: 'alert', title: '操作失败', message: '请稍后重试' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm" onClick={onClose} role="dialog" aria-modal="true">
      <div className="bg-white rounded-xl shadow-elevated border border-slate-200 w-full max-w-md mx-4" onClick={(e) => e.stopPropagation()}>
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="font-semibold text-slate-900">添加医生</h3>
          <button onClick={onClose} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100" aria-label="关闭"><X size={16} /></button>
        </div>
        <div className="p-4 space-y-3">
          {([
            { key: 'name', label: '姓名', required: true },
            { key: 'title', label: '职称', required: false },
            { key: 'hospital', label: '医院', required: true },
            { key: 'department', label: '科室', required: false },
            { key: 'specialty', label: '专业方向', required: false },
            { key: 'city', label: '城市', required: false },
            { key: 'phone', label: '电话', required: false },
            { key: 'tags', label: '标签（逗号分隔）', required: false },
          ] as const).map(({ key, label, required }) => (
            <div key={key}>
              <label className="text-xs text-slate-500 mb-1 block">{label}{required && <span className="text-alert-500 ml-0.5">*</span>}</label>
              <input
                type="text"
                value={form[key as keyof typeof form]}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
                placeholder={`请输入${label}`}
              />
            </div>
          ))}
        </div>
        <div className="p-4 border-t border-slate-100 flex justify-end gap-2">
          <button onClick={onClose} className="px-4 py-2 text-sm text-slate-500 hover:bg-slate-100 rounded-lg transition-colors">取消</button>
          <button onClick={handleSubmit} disabled={submitting || !form.name || !form.hospital} className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 disabled:opacity-50 transition-colors shadow-sm">
            {submitting ? '添加中...' : '确认添加'}
          </button>
        </div>
      </div>
    </div>
  );
}


function AddCommunicationModal({ onClose, onRefresh, profiles }: { onClose: () => void; onRefresh: () => void; profiles: DoctorProfile[] }) {
  const addToast = useAppStore(s => s.addToast);
  const [form, setForm] = useState({ doctor_id: '', doctor_name: '', type: '', channel: '', content: '', outcome: '', follow_up_needed: false, follow_up_date: '' });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async () => {
    if (!form.doctor_id || !form.type) return;
    setSubmitting(true);
    try {
      await doctorAPI.addCommunication(form);
      onRefresh();
      onClose();
    } catch {
      addToast({ type: 'alert', title: '操作失败', message: '请稍后重试' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm" onClick={onClose} role="dialog" aria-modal="true">
      <div className="bg-white rounded-xl shadow-elevated border border-slate-200 w-full max-w-md mx-4" onClick={(e) => e.stopPropagation()}>
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="font-semibold text-slate-900">记录沟通</h3>
          <button onClick={onClose} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100" aria-label="关闭"><X size={16} /></button>
        </div>
        <div className="p-4 space-y-3">
          <div>
            <label className="text-xs text-slate-500 mb-1 block">医生<span className="text-alert-500 ml-0.5">*</span></label>
            <select
              value={form.doctor_id}
              onChange={(e) => {
                const doctor = profiles.find((d) => d.id === e.target.value);
                setForm({ ...form, doctor_id: e.target.value, doctor_name: doctor?.name || '' });
              }}
              className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
            >
              <option value="">请选择医生</option>
              {profiles.map((d) => <option key={d.id} value={d.id}>{d.name} - {d.hospital}</option>)}
            </select>
          </div>
          {([
            { key: 'type', label: '沟通类型', options: ['学术资料发送', '产品咨询回复', '学术会议邀请', '日常拜访', '电话沟通', '微信沟通'] },
            { key: 'channel', label: '沟通渠道', options: ['邮件', '电话', '微信', '短信', '拜访'] },
          ] as const).map(({ key, label, options }) => (
            <div key={key}>
              <label className="text-xs text-slate-500 mb-1 block">{label}<span className="text-alert-500 ml-0.5">*</span></label>
              <select
                value={form[key as keyof typeof form] as string}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              >
                <option value="">请选择</option>
                {options.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </div>
          ))}
          <div>
            <label className="text-xs text-slate-500 mb-1 block">沟通内容</label>
            <textarea
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
              rows={3}
              className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30 resize-none"
              placeholder="描述本次沟通的主要内容..."
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 mb-1 block">沟通结果</label>
            <input
              type="text"
              value={form.outcome}
              onChange={(e) => setForm({ ...form, outcome: e.target.value })}
              className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              placeholder="如：已阅读、待确认、满意..."
            />
          </div>
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.follow_up_needed}
              onChange={(e) => setForm({ ...form, follow_up_needed: e.target.checked })}
              className="rounded border-slate-300 text-medical-600 focus:ring-medical-500"
            />
            <span className="text-sm text-slate-600">需要后续跟进</span>
          </div>
        </div>
        <div className="p-4 border-t border-slate-100 flex justify-end gap-2">
          <button onClick={onClose} className="px-4 py-2 text-sm text-slate-500 hover:bg-slate-100 rounded-lg transition-colors">取消</button>
          <button onClick={handleSubmit} disabled={submitting || !form.doctor_id || !form.type} className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 disabled:opacity-50 transition-colors shadow-sm">
            {submitting ? '保存中...' : '保存记录'}
          </button>
        </div>
      </div>
    </div>
  );
}


function CreateCampaignModal({ onClose, onRefresh }: { onClose: () => void; onRefresh: () => void }) {
  const addToast = useAppStore(s => s.addToast);
  const [form, setForm] = useState({ name: '', type: '', target_department: '', target_level: '', message_template: '', channels: [] as string[], scheduled_date: '' });
  const [submitting, setSubmitting] = useState(false);
  const channelOptions = ['短信', '邮件', '微信', '电话'];

  const toggleChannel = (ch: string) => {
    setForm(prev => ({
      ...prev,
      channels: prev.channels.includes(ch) ? prev.channels.filter((c: string) => c !== ch) : [...prev.channels, ch],
    }));
  };

  const handleSubmit = async () => {
    if (!form.name || !form.type) return;
    setSubmitting(true);
    try {
      await doctorAPI.createCampaign({ ...form, status: 'draft' });
      onRefresh();
      onClose();
    } catch {
      addToast({ type: 'alert', title: '操作失败', message: '请稍后重试' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm" onClick={onClose} role="dialog" aria-modal="true">
      <div className="bg-white rounded-xl shadow-elevated border border-slate-200 w-full max-w-md mx-4" onClick={(e) => e.stopPropagation()}>
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="font-semibold text-slate-900">创建推广活动</h3>
          <button onClick={onClose} className="p-1 rounded-lg text-slate-400 hover:bg-slate-100" aria-label="关闭"><X size={16} /></button>
        </div>
        <div className="p-4 space-y-3">
          {([
            { key: 'name', label: '活动名称', placeholder: '如：心血管新药学术推广' },
            { key: 'type', label: '活动类型', placeholder: '如：学术推广、产品通知、数据分享' },
            { key: 'target_department', label: '目标科室', placeholder: '留空表示所有科室' },
            { key: 'target_level', label: '目标职称', placeholder: '如：主任医师、副主任医师' },
            { key: 'scheduled_date', label: '计划日期', placeholder: '如：2024-02-01' },
          ] as const).map(({ key, label, placeholder }) => (
            <div key={key}>
              <label className="text-xs text-slate-500 mb-1 block">{label}</label>
              <input
                type={key === 'scheduled_date' ? 'date' : 'text'}
                value={form[key as keyof typeof form] as string}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30"
                placeholder={placeholder}
              />
            </div>
          ))}
          <div>
            <label className="text-xs text-slate-500 mb-1 block">触达渠道</label>
            <div className="flex flex-wrap gap-2">
              {channelOptions.map((ch) => (
                <button
                  key={ch}
                  onClick={() => toggleChannel(ch)}
                  className={`px-3 py-1 rounded-lg text-xs transition-colors ${
                    form.channels.includes(ch) ? 'bg-medical-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
                  }`}
                >
                  {ch}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="text-xs text-slate-500 mb-1 block">消息模板</label>
            <textarea
              value={form.message_template}
              onChange={(e) => setForm({ ...form, message_template: e.target.value })}
              rows={3}
              className="w-full px-3 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-medical-500/30 resize-none"
              placeholder="输入推广消息模板..."
            />
          </div>
        </div>
        <div className="p-4 border-t border-slate-100 flex justify-end gap-2">
          <button onClick={onClose} className="px-4 py-2 text-sm text-slate-500 hover:bg-slate-100 rounded-lg transition-colors">取消</button>
          <button onClick={handleSubmit} disabled={submitting || !form.name || !form.type} className="px-4 py-2 bg-medical-600 text-white text-sm font-medium rounded-lg hover:bg-medical-500 disabled:opacity-50 transition-colors shadow-sm">
            {submitting ? '创建中...' : '创建活动'}
          </button>
        </div>
      </div>
    </div>
  );
}
