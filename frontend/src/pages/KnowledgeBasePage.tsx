import { useCallback, useState, useEffect } from 'react';
import {
  BookOpen, Search, Plus, Trash2, Tag, FileText,
  Filter, Save, X, Eye,
} from 'lucide-react';
import { knowledgeBaseAPI } from '../services/api';
import type { KnowledgeDoc } from '../types';
import { useAppStore } from '../store';
import { PageHeading } from '../editorial/Workspace';

export default function KnowledgeBasePage() {
  const addToast = useAppStore(s => s.addToast);
  const [docs, setDocs] = useState<KnowledgeDoc[]>([]);
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [showNew, setShowNew] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newContent, setNewContent] = useState('');
  const [newCategory, setNewCategory] = useState('general');
  const [newTags, setNewTags] = useState('');
  const [selectedDoc, setSelectedDoc] = useState<KnowledgeDoc | null>(null);

  const fetchData = useCallback(() => {
    return knowledgeBaseAPI.getAll().then(res => {
      const docs = Array.isArray(res) ? res : res.documents || res.data || [];
      setDocs(docs);
    }).catch(() => {
      addToast({ type: 'alert', title: '加载失败', message: '知识库数据加载失败' });
    });
  }, [addToast]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const handleSearch = async () => {
    if (!search.trim()) {
      fetchData();
      return;
    }
    try {
      const res = await knowledgeBaseAPI.search(search);
      setDocs(res.documents || []);
    } catch {
      addToast({ type: 'alert', title: '搜索失败', message: '知识库搜索出错' });
    }
  };

  const handleAdd = async () => {
    if (!newTitle.trim() || !newContent.trim()) return;
    try {
      await knowledgeBaseAPI.add(newTitle, newContent, newCategory, newTags.split(',').map(t => t.trim()).filter(Boolean));
      setNewTitle('');
      setNewContent('');
      setNewCategory('general');
      setNewTags('');
      setShowNew(false);
      fetchData();
    } catch {
      addToast({ type: 'alert', title: '添加失败', message: '文档添加失败' });
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await knowledgeBaseAPI.delete(id);
      fetchData();
      if (selectedDoc?.id === id) setSelectedDoc(null);
    } catch {
      addToast({ type: 'alert', title: '删除失败', message: '文档删除失败' });
    }
  };

  const categories = [...new Set(docs.map(d => d.category || 'general'))];

  const filteredDocs = docs.filter(d => {
    if (selectedCategory && (d.category || 'general') !== selectedCategory) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeading
        title="知识库管理"
        description="RAG 知识库，为 AI Agent 提供业务上下文与专业知识"
        action={<button
          onClick={() => setShowNew(!showNew)}
          className="flex items-center gap-1.5 px-3 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors"
        >
          {showNew ? <X size={16} /> : <Plus size={16} />}
          {showNew ? '取消' : '新增文档'}
        </button>}
      />

      {showNew && (
        <div className="bg-white backdrop-blur rounded-xl border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">新增文档</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="文档标题..."
              aria-label="文档标题"
              className="px-3 py-2 text-sm bg-slate-100 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
            />
            <div className="flex gap-2">
              <select
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                aria-label="文档分类"
                className="flex-1 px-3 py-2 text-sm bg-slate-100 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30"
              >
                <option value="general">通用</option>
                <option value="product">产品知识</option>
                <option value="policy">政策法规</option>
                <option value="faq">常见问题</option>
                <option value="support">客服支持</option>
              </select>
            </div>
          </div>
          <textarea
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            placeholder="文档内容..."
            aria-label="文档内容"
            className="w-full px-3 py-2 text-sm bg-slate-100 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 mt-3 min-h-24 resize-y"
          />
          <input
            type="text"
            value={newTags}
            onChange={(e) => setNewTags(e.target.value)}
            placeholder="标签，逗号分隔..."
            aria-label="文档标签"
            className="w-full px-3 py-2 text-sm bg-slate-100 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-medical-500/30 mt-3"
          />
          <div className="flex justify-end gap-2 mt-3">
            <button
              onClick={handleAdd}
              className="px-4 py-2 bg-brand-500 text-white text-sm font-medium rounded-lg hover:bg-brand-600 transition-colors flex items-center gap-1.5"
            >
              <Save size={14} />
              保存
            </button>
          </div>
        </div>
      )}

      <div className="page-toolbar">
        <div className="flex-1 flex gap-2 min-w-[220px]">
          <div className="flex-1 flex items-center gap-2 bg-slate-100 border border-slate-200 rounded-lg px-3">
            <Search size={14} className="text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="语义搜索知识库..."
              aria-label="搜索知识库"
              className="flex-1 bg-transparent py-2 text-sm focus:outline-none"
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            />
          </div>
          <button
            onClick={handleSearch}
            className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
          >
            搜索
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          <Filter size={14} className="text-slate-400" />
          <button
            onClick={() => setSelectedCategory('')}
            className={`px-2 py-1 text-xs rounded-lg transition-colors ${!selectedCategory ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}
          >
            全部
          </button>
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setSelectedCategory(cat === selectedCategory ? '' : cat)}
              className={`px-2 py-1 text-xs rounded-lg transition-colors ${selectedCategory === cat ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {filteredDocs.length === 0 ? (
        <div className="card-medical p-12 text-center">
          <BookOpen size={48} className="text-slate-400 mx-auto mb-3" />
          <p className="text-slate-500">知识库为空，请先添加文档</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="space-y-3">
            {filteredDocs.map((doc) => (
              <div
                key={doc.id}
                onClick={() => setSelectedDoc(doc)}
                className={`p-4 rounded-xl border cursor-pointer transition-all ${
                  selectedDoc?.id === doc.id
                    ? 'border-medical-500/50 bg-brand-500/5'
                    : 'border-slate-200 hover:border-slate-200 bg-white'
                }`}
              >
                <div className="flex items-start gap-2">
                  <FileText size={16} className="text-slate-400 mt-0.5 flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-slate-800 truncate">{doc.title}</p>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="text-xs text-slate-400">{doc.category || 'general'}</span>
                      {Array.isArray(doc.tags) && doc.tags.length > 0 && (
                        <div className="flex gap-1">
                          {doc.tags.slice(0, 2).map((tag) => (
                            <span key={tag} className="text-[10px] px-1.5 py-0.5 bg-slate-100 text-slate-400 rounded">
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="lg:col-span-2 bg-white backdrop-blur rounded-xl border border-slate-200 p-5">
            {selectedDoc ? (
              <div>
                <div className="flex items-start justify-between gap-3 mb-4">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-800">{selectedDoc.title}</h3>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="text-xs text-slate-400">{selectedDoc.category || 'general'}</span>
                      <span className="text-xs text-slate-400">·</span>
                      <span className="text-xs text-slate-400">{new Date(selectedDoc.created_at).toLocaleDateString('zh-CN')}</span>
                    </div>
                  </div>
                  <button
                    onClick={() => handleDelete(selectedDoc.id)}
                    className="p-1.5 text-slate-400 hover:text-alert-600 transition-colors"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
                {Array.isArray(selectedDoc.tags) && selectedDoc.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1 mb-3">
                    {selectedDoc.tags.map((tag) => (
                      <span key={tag} className="flex items-center gap-0.5 text-xs px-2 py-0.5 bg-medical-50 text-medical-600 rounded-full">
                        <Tag size={10} />
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
                <div className="p-4 bg-slate-50 rounded-lg">
                  <p className="text-sm text-slate-700 whitespace-pre-wrap">{selectedDoc.content}</p>
                </div>
              </div>
            ) : (
              <div className="h-full flex items-center justify-center text-slate-400">
                <div className="text-center">
                  <Eye size={32} className="text-slate-400 mx-auto mb-2" />
                  <p className="text-xs">选择文档查看详情</p>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
