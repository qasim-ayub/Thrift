import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Home, Search, PlusSquare, Flame, User } from 'lucide-react';

const BottomNav = () => {
  const navigate = useNavigate();
  const location = useLocation();

  const navItems = [
    { path: '/feed', icon: Home, label: 'Home', testId: 'nav-home' },
    { path: '/search', icon: Search, label: 'Search', testId: 'nav-search' },
    { path: '/create', icon: PlusSquare, label: 'Sell', testId: 'nav-create' },
    { path: '/drops', icon: Flame, label: 'Drops', testId: 'nav-drops' },
    { path: '/profile', icon: User, label: 'Profile', testId: 'nav-profile' },
  ];

  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 border-t border-border/10 bg-background/80 backdrop-blur-xl">
      <div className="max-w-md mx-auto flex justify-around items-center h-16">
        {navItems.map(({ path, icon: Icon, label, testId }) => {
          const isActive = location.pathname === path;
          return (
            <button
              key={path}
              data-testid={testId}
              onClick={() => navigate(path)}
              className="flex flex-col items-center justify-center min-w-[60px] h-full group"
            >
              <Icon
                className={`w-6 h-6 mb-0.5 transition-all ${
                  isActive
                    ? 'text-primary scale-110'
                    : 'text-muted-foreground group-hover:text-foreground group-hover:scale-105'
                }`}
                strokeWidth={1.5}
              />
              <span
                className={`text-[10px] font-medium transition-colors ${
                  isActive ? 'text-primary' : 'text-muted-foreground group-hover:text-foreground'
                }`}
              >
                {label}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
};

export default BottomNav;
