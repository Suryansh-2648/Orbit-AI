import { motion } from 'motion/react';

/**
 * React Bits — AnimatedContent smooth reveal container.
 */
export default function AnimatedContent({
  children,
  distance = 24,
  direction = 'vertical',
  duration = 0.45,
  delay = 0,
  className = '',
}) {
  const initialOffset =
    direction === 'horizontal' ? { x: distance, y: 0 } : { x: 0, y: distance };

  return (
    <motion.div
      initial={{ ...initialOffset, opacity: 0 }}
      animate={{ x: 0, y: 0, opacity: 1 }}
      transition={{ duration, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}
