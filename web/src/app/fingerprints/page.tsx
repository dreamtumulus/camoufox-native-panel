'use client'

import { useState } from 'react'
import { Fingerprint, RefreshCw } from 'lucide-react'

import { fingerprintAPI, type FingerprintPreview } from '@/lib/api'

const OS_OPTIONS = [
  { value: 'windows', label: 'Windows' },
  { value: 'macos', label: 'macOS' },
  { value: 'linux', label: 'Linux' },
]

function screenOf(preview: FingerprintPreview | null) {
  const screen = preview?.sample.screen
  return screen?.width && screen?.height ? `${screen.width} × ${screen.height}` : '—'
}

export default function FingerprintsPage() {
  const [os, setOs] = useState('windows')
  const [preview, setPreview] = useState<FingerprintPreview | null>(null)
  const [history, setHistory] = useState<{ id: number; preview: FingerprintPreview }[]>([])
  const [sequence, setSequence] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function generate() {
    setBusy(true)
    setError(null)
    try {
      const next = await fingerprintAPI.generate(os)
      const id = sequence + 1
      setSequence(id)
      setPreview(next)
      setHistory(current => [{ id, preview: next }, ...current].slice(0, 5))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause))
    } finally {
      setBusy(false)
    }
  }

  const sample = preview?.sample
  const navigator = sample?.navigator

  return (
    <>
      <header className="sticky top-0 z-20 flex h-[52px] items-center gap-3 border-b border-line bg-canvas/85 px-5 backdrop-blur">
        <Fingerprint size={17} />
        <h1 className="text-[14px] font-semibold">Camoufox 原生指纹</h1>
      </header>

      <main className="mx-auto flex max-w-[1100px] flex-col gap-5 px-5 py-6">
        <section className="rounded-lg border border-line bg-surface p-5">
          <h2 className="text-[16px] font-semibold">原版随机生成</h2>
          <p className="mt-1 text-[12px] leading-5 text-ink-dim">
            使用官方 Camoufox 运行时搭配的 fpgen 模型。每次点击都会重新抽取，沿用原项目的生成、转换和一致性校验机制；同系统配置的显卡在启动时跟随本机。
          </p>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1.5 text-[12px] text-ink-dim">
              操作系统
              <select className="input min-w-[180px]" value={os} disabled={busy} onChange={event => setOs(event.target.value)}>
                {OS_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
              </select>
            </label>
            <button type="button" className="btn btn-primary flex items-center gap-2" disabled={busy} onClick={generate}>
              <RefreshCw size={14} className={busy ? 'animate-spin' : undefined} />
              {busy ? '正在生成…' : preview ? '重新生成' : '生成指纹'}
            </button>
          </div>
          {error && <p role="alert" className="mt-3 text-[12px] text-danger">{error}</p>}
        </section>

        {preview && sample && (
          <section className="rounded-lg border border-line bg-surface p-5">
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="浏览器 User-Agent" value={navigator?.userAgent} wide />
              <Field label="操作系统" value={sample.os} />
              <Field label="平台" value={navigator?.platform} />
              <Field label="显卡厂商" value={sample.gpu?.vendor} />
              <Field label="显卡型号" value={sample.gpu?.renderer} />
              <Field label="屏幕" value={screenOf(preview)} />
              <Field label="CPU 线程" value={navigator?.hardwareConcurrency} />
              <Field label="设备内存" value={navigator?.deviceMemory ? `${navigator.deviceMemory} GB` : null} />
              <Field label="语言" value={navigator?.languages?.join(', ')} />
            </div>
            <details className="mt-5">
              <summary className="cursor-pointer text-[12px] text-ink-dim">查看完整原始样本</summary>
              <pre className="mt-3 max-h-[440px] overflow-auto rounded-md border border-line bg-canvas p-3 text-[11px] leading-5 text-ink-dim">{JSON.stringify(preview, null, 2)}</pre>
            </details>
          </section>
        )}

        {history.length > 1 && (
          <section className="rounded-lg border border-line bg-surface p-5">
            <h2 className="text-[14px] font-semibold">最近 {history.length} 次生成</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-[11px]">
                <thead className="text-left text-ink-faint">
                  <tr><th className="py-2 pr-3 font-normal">次数</th><th className="py-2 pr-3 font-normal">系统</th><th className="py-2 pr-3 font-normal">显卡</th><th className="py-2 font-normal">屏幕 / 线程</th></tr>
                </thead>
                <tbody>
                  {history.map(item => (
                    <tr key={item.id} className="border-t border-line align-top">
                      <td className="py-2 pr-3 font-mono">#{item.id}</td>
                      <td className="py-2 pr-3">{item.preview.sample.os}</td>
                      <td className="max-w-[520px] break-all py-2 pr-3 font-mono text-ink-dim">{item.preview.sample.gpu?.renderer ?? '—'}</td>
                      <td className="whitespace-nowrap py-2 text-ink-dim">{screenOf(item.preview)} / {item.preview.sample.navigator?.hardwareConcurrency ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>
    </>
  )
}

function Field({ label, value, wide = false }: { label: string; value?: string | number | null; wide?: boolean }) {
  return (
    <div className={wide ? 'md:col-span-2' : undefined}>
      <div className="text-[11px] text-ink-faint">{label}</div>
      <div className="mt-1 break-all font-mono text-[12px] leading-5">{value ?? '—'}</div>
    </div>
  )
}
