import "@testing-library/jest-dom";
import "@/i18n";

// ResizeObserver polyfill for Recharts in JSDOM
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

globalThis.ResizeObserver = ResizeObserverMock;
