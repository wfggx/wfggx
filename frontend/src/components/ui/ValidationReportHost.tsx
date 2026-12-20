/** 全局校核报告弹窗：视图/矩阵/语义网保存后由 useGraphEdits 派发事件。 */
import { useEffect, useState } from 'react'
import { ShieldAlert, X, Crosshair } from 'lucide-react'
import type { ApiViolation } from '@/lib/http'

type Detail = ApiViolation[]

export default function ValidationReportHost() {
  const [items, setItems] = useState<Detail>([])

  useEffect(() => {
    const onReport = (e: Event) => {
      const list = (e as CustomEvent<Detail>).detail || []
      setItems(Array.isArray(list) ? list : [])
    }
    window.addEventListener('dkg:validation-report', onReport)
    return () => window.removeEventListener('dkg:validation-report', onReport)
  }, [])

  if (!items.length) return null

  const errors = items.filter(v => v.severity === 'error')
  const warnings = items.filter(v => v.severity === 'warning')

  function locate(target?: string | null) {
    if (!target) return
    window.dispatchEvent(new CustomEvent('dkg:validation-locate', { detail: target }))
    setItems([])
  }

  return (
    <div className="modal-backdrop" onClick={() => setItems([])}>
      <div className="modal" style={{ width: 'min(720px, 100%)' }} onClick={e => e.stopPropagation()}>
        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
          <div className="card-title" style={{ fontSize: 16 }}>
            <ShieldAlert size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />
            实例数据校核报告
          </div>
          <button className="btn btn-sm" onClick={() => setItems([])} title="关闭"><X size={14} /></button>
        </div>
        <p className="text-sm text-muted" style={{ marginTop: 8 }}>
          错误 {errors.length} 项（阻断入库） · 警告 {warnings.length} 项（已保存，需人工确认）
        </p>
        <div className="stack" style={{ gap: 6, marginTop: 12, maxHeight: '58vh', overflow: 'auto' }}>
          {[...errors, ...warnings].map((v, i) => (
            <div key={`${v.rule}-${i}`} className="row"
              style={{ gap: 10, alignItems: 'flex-start', padding: '8px 10px',
                border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)' }}>
              <span className={`badge ${v.severity === 'error' ? 'badge-danger' : 'badge-warn'}`}>
                {v.rule} · {v.severity === 'error' ? '错误' : '警告'}
              </span>
              <span style={{ flex: 1, fontSize: 13 }}>{v.message_zh}</span>
              {v.target_id && (
                <button className="btn btn-sm" onClick={() => locate(v.target_id)}
                  title={`定位 ${v.target_id}`}>
                  <Crosshair size={12} /> {v.target_id}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
