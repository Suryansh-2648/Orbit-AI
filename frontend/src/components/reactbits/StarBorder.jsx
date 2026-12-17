/**
 * React Bits — StarBorder animated perimeter glow wrapper.
 */
export default function StarBorder({
  as: Component = 'button',
  className = '',
  innerClassName = '',
  color = '#818cf8',
  speed = '5s',
  thickness = 1,
  children,
  ...rest
}) {
  return (
    <Component
      className={`relative inline-block overflow-hidden rounded-xl ${className}`}
      style={{
        padding: `${thickness}px`,
        ...rest.style,
      }}
      {...rest}
    >
      <div
        className="absolute w-[300%] h-[50%] opacity-80 bottom-[-11px] right-[-250%] rounded-full animate-star-movement-bottom z-0"
        style={{
          background: `radial-gradient(circle, ${color}, transparent 15%)`,
          animationDuration: speed,
        }}
      />
      <div
        className="absolute w-[300%] h-[50%] opacity-80 top-[-10px] left-[-250%] rounded-full animate-star-movement-top z-0"
        style={{
          background: `radial-gradient(circle, ${color}, transparent 15%)`,
          animationDuration: speed,
        }}
      />
      <div
        className={`relative z-10 bg-gradient-to-b from-slate-900 to-slate-950 border border-slate-800/80 text-white rounded-[11px] ${innerClassName}`}
      >
        {children}
      </div>
    </Component>
  );
}
