import React, { useState } from 'react';
import { Heart, MessageCircle, Send } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const FeedPost = ({ item, onLikeToggle }) => {
  const navigate = useNavigate();
  const [isLiked, setIsLiked] = useState(item.is_liked);
  const [likesCount, setLikesCount] = useState(item.likes_count);
  const [currentImageIndex, setCurrentImageIndex] = useState(0);

  const handleLike = async (e) => {
    e.stopPropagation();
    try {
      const response = await axios.post(
        `${API}/items/${item.item_id}/like`,
        {},
        { withCredentials: true }
      );
      const newIsLiked = response.data.is_liked;
      setIsLiked(newIsLiked);
      setLikesCount(prev => newIsLiked ? prev + 1 : prev - 1);
      if (onLikeToggle) onLikeToggle();
    } catch (error) {
      toast.error('Failed to like item');
    }
  };

  const handleImageClick = () => {
    if (item.images.length > 1) {
      setCurrentImageIndex((prev) => (prev + 1) % item.images.length);
    }
  };

  return (
    <div data-testid={`feed-post-${item.item_id}`} className="bg-card border-b border-border/50 pb-6 animate-slide-up">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3">
        <div
          className="flex items-center gap-3 cursor-pointer"
          onClick={() => navigate(`/user/${item.seller_id}`)}
        >
          {item.seller_picture ? (
            <img
              src={item.seller_picture}
              alt={item.seller_name}
              className="w-9 h-9 rounded-full object-cover border border-border"
            />
          ) : (
            <div className="w-9 h-9 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold">
              {item.seller_name[0]?.toUpperCase()}
            </div>
          )}
          <span className="font-semibold text-sm">{item.seller_name}</span>
        </div>
        <span className="text-xs text-muted-foreground">{item.category}</span>
      </div>

      {/* Image */}
      <div className="relative aspect-[4/5] bg-muted cursor-pointer" onClick={handleImageClick}>
        {item.images.length > 0 ? (
          <img
            src={item.images[currentImageIndex]}
            alt={item.title}
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-muted-foreground">
            No Image
          </div>
        )}
        {item.images.length > 1 && (
          <div className="absolute bottom-4 right-4 px-2 py-1 bg-black/70 text-white text-xs rounded-full">
            {currentImageIndex + 1}/{item.images.length}
          </div>
        )}
        <div className="absolute top-4 left-4 px-3 py-1.5 bg-black/70 backdrop-blur-sm text-white font-bold text-lg" style={{ fontFamily: 'Manrope, sans-serif' }}>
          ${item.price}
        </div>
        {item.is_sold && (
          <div className="absolute inset-0 bg-black/60 flex items-center justify-center">
            <div className="px-6 py-3 bg-destructive text-destructive-foreground font-bold text-xl tracking-wide" style={{ fontFamily: 'Manrope, sans-serif' }}>
              SOLD OUT
            </div>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-5">
          <button
            data-testid={`like-button-${item.item_id}`}
            onClick={handleLike}
            className="flex items-center gap-1.5 group active:scale-95 transition-transform"
          >
            <Heart
              className={`w-6 h-6 transition-all ${
                isLiked
                  ? 'fill-primary text-primary'
                  : 'text-foreground group-hover:text-primary group-hover:scale-110'
              }`}
              strokeWidth={1.5}
            />
            {likesCount > 0 && (
              <span className="text-sm font-medium" style={{ fontFamily: 'Manrope, sans-serif' }}>
                {likesCount}
              </span>
            )}
          </button>
          <button
            data-testid={`comment-button-${item.item_id}`}
            onClick={() => navigate(`/item/${item.item_id}`)}
            className="flex items-center gap-1.5 group active:scale-95 transition-transform"
          >
            <MessageCircle className="w-6 h-6 text-foreground group-hover:text-primary group-hover:scale-110 transition-all" strokeWidth={1.5} />
          </button>
        </div>
        <button
          onClick={() => navigate(`/item/${item.item_id}`)}
          className="text-primary text-sm font-semibold hover:opacity-80 active:scale-95 transition-all"
          style={{ fontFamily: 'Manrope, sans-serif' }}
        >
          View Details
        </button>
      </div>

      {/* Caption */}
      <div className="px-4">
        <h3 className="font-bold text-base mb-1" style={{ fontFamily: 'Manrope, sans-serif' }}>
          {item.title}
        </h3>
        <p className="text-sm text-muted-foreground line-clamp-2">{item.description}</p>
        {(item.brand || item.size || item.condition) && (
          <div className="flex flex-wrap gap-2 mt-2">
            {item.brand && (
              <span className="text-xs px-2 py-0.5 bg-muted rounded-full">{item.brand}</span>
            )}
            {item.size && (
              <span className="text-xs px-2 py-0.5 bg-muted rounded-full">Size {item.size}</span>
            )}
            {item.condition && (
              <span className="text-xs px-2 py-0.5 bg-muted rounded-full">{item.condition}</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default FeedPost;
