import React from 'react';
import { useNavigate } from 'react-router-dom';

const ProductCard = ({ item }) => {
  const navigate = useNavigate();

  return (
    <div
      data-testid={`product-card-${item.item_id}`}
      onClick={() => navigate(`/item/${item.item_id}`)}
      className="cursor-pointer group active:scale-[0.98] transition-transform"
    >
      <div className="relative aspect-square bg-muted overflow-hidden">
        {item.images.length > 0 ? (
          <img
            src={item.images[0]}
            alt={item.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-muted-foreground text-xs">
            No Image
          </div>
        )}
        {item.is_sold && (
          <div className="absolute inset-0 bg-black/60 flex items-center justify-center">
            <span className="text-white font-bold text-sm" style={{ fontFamily: 'Manrope, sans-serif' }}>
              SOLD
            </span>
          </div>
        )}
      </div>
      <div className="py-2">
        <p className="font-bold text-sm mb-0.5" style={{ fontFamily: 'Manrope, sans-serif' }}>
          ${item.price}
        </p>
        <p className="text-xs text-muted-foreground line-clamp-1">{item.title}</p>
      </div>
    </div>
  );
};

export default ProductCard;
