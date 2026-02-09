import React, { useState, useEffect } from 'react';
import { formatDistanceToNow } from 'date-fns';

const DropTimer = ({ dropTime }) => {
  const [timeLeft, setTimeLeft] = useState('');
  const [isLive, setIsLive] = useState(false);

  useEffect(() => {
    const calculateTime = () => {
      const now = new Date();
      const drop = new Date(dropTime);
      const diff = drop - now;

      if (diff <= 0) {
        setIsLive(true);
        setTimeLeft('LIVE NOW');
        return;
      }

      const days = Math.floor(diff / (1000 * 60 * 60 * 24));
      const hours = Math.floor((diff % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
      const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
      const seconds = Math.floor((diff % (1000 * 60)) / 1000);

      if (days > 0) {
        setTimeLeft(`${days}d ${hours}h ${minutes}m`);
      } else if (hours > 0) {
        setTimeLeft(`${hours}h ${minutes}m ${seconds}s`);
      } else {
        setTimeLeft(`${minutes}m ${seconds}s`);
      }
    };

    calculateTime();
    const interval = setInterval(calculateTime, 1000);

    return () => clearInterval(interval);
  }, [dropTime]);

  return (
    <div
      className={`text-2xl font-bold tracking-tight ${
        isLive ? 'text-primary animate-pulse' : 'text-foreground'
      }`}
      style={{ fontFamily: 'Manrope, sans-serif' }}
    >
      {timeLeft}
    </div>
  );
};

export default DropTimer;
