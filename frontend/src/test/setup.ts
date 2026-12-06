import '@testing-library/jest-dom/vitest';
import { vi } from 'vitest';

Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

vi.stubGlobal('ResizeObserver', ResizeObserverMock);

window.requestAnimationFrame = (callback: FrameRequestCallback) =>
  window.setTimeout(() => callback(0), 0);
window.cancelAnimationFrame = (handle: number) => window.clearTimeout(handle);
window.scrollTo = vi.fn();
Element.prototype.scrollIntoView = vi.fn();

// jsdom 未实现带 pseudoElt 的 getComputedStyle；AntD Modal 会触发该调用。
// 去掉第二个参数即可避免无意义的 stderr，不影响组件行为。
const originalGetComputedStyle = window.getComputedStyle.bind(window);
window.getComputedStyle = ((element: Element) =>
  originalGetComputedStyle(element)) as typeof window.getComputedStyle;
