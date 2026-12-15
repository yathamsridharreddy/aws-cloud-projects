import { useEffect, useState } from 'react';

/** Calls `load` now, every `ms` milliseconds, and whenever the window regains focus. */
export function usePolling(load, ms = 30000) {
  useEffect(() => {
    load();
    const timer = setInterval(load, ms);
    const onFocus = () => load();
    window.addEventListener('focus', onFocus);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', onFocus);
    };
  }, [load, ms]);
}

/** Adds `in-view` once the element scrolls into view (used for reveal animations). */
export function useReveal(ref) {
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined') {
      el?.classList.add('in-view');
      return undefined;
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        el.classList.add('in-view');
        observer.disconnect();
      }
    }, { threshold: 0.15 });
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);
}

/** Debounces a changing value; useful for search boxes. */
export function useDebounced(value, delay = 300) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}
