/**
 * Copyright 2025 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

'use client';

import React, { useState, useEffect } from 'react';
import { AssetGroup } from '@/lib/types';
import { assetsAPI } from '@/lib/api/assets';
import { X, Check, Image as ImageIcon, Film, FileText, Search } from 'lucide-react';

interface AssetSelectorProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (asset: AssetGroup) => void;
  assetTypes?: string[]; // Filter by asset types (IMAGE, VIDEO, etc.)
  title?: string;
}

export function AssetSelector({
  isOpen,
  onClose,
  onSelect,
  assetTypes = ['IMAGE'],
  title = 'Select Asset'
}: AssetSelectorProps) {
  const [assets, setAssets] = useState<AssetGroup[]>([]);
  const [filteredAssets, setFilteredAssets] = useState<AssetGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<AssetGroup | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    if (isOpen) {
      fetchAssets();
    }
  }, [isOpen]);

  useEffect(() => {
    // Filter assets based on search query and asset types
    let filtered = assets.filter(asset => {
      // Check if the category matches exactly or if it's empty/undefined (show all in that case)
      if (!assetTypes || assetTypes.length === 0) return true;
      
      // For IMAGE filtering, be very inclusive
      if (assetTypes.includes('IMAGE')) {
        // Include if category is IMAGE (any case)
        if (asset.category?.toUpperCase() === 'IMAGE') return true;
        
        // Include if category is empty/undefined (likely legacy images)
        if (!asset.category || asset.category === '') return true;
        
        // Exclude only if explicitly VIDEO or LINKEDIN_POST
        const upperCategory = asset.category?.toUpperCase();
        if (upperCategory === 'VIDEO' || upperCategory === 'LINKEDIN_POST') return false;
        
        // Include everything else as potentially an image
        return true;
      }
      
      // For other asset types, check exact match
      if (assetTypes.includes(asset.category)) return true;
      
      // Also check case-insensitive match
      const categoryUpper = asset.category?.toUpperCase();
      if (categoryUpper && assetTypes.includes(categoryUpper)) return true;
      
      return false;
    });

    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      filtered = filtered.filter(asset => {
        // Search in name
        if (asset.name.toLowerCase().includes(query)) return true;
        
        // Search in category
        if (asset.category?.toLowerCase().includes(query)) return true;
        
        // Search in tags
        if (asset.tags && asset.tags.length > 0) {
          return asset.tags.some(tag => tag.toLowerCase().includes(query));
        }
        
        return false;
      });
    }

    setFilteredAssets(filtered);
  }, [assets, searchQuery, assetTypes]);

  const fetchAssets = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await assetsAPI.listAssetGroups();
      setAssets(data);
    } catch (err) {
      console.error('Error fetching assets:', err);
      setError('Failed to load assets');
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = () => {
    if (selectedAsset) {
      onSelect(selectedAsset);
      // Don't close here - let the parent component handle it after successful processing
    }
  };

  const getAssetIcon = (category: string) => {
    switch (category) {
      case 'IMAGE':
        return <ImageIcon className="w-4 h-4" />;
      case 'VIDEO':
        return <Film className="w-4 h-4" />;
      default:
        return <FileText className="w-4 h-4" />;
    }
  };

  if (!isOpen) return null;

  return (
    <div 
      className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4 overflow-y-auto"
      onClick={(e) => {
        // Close modal when clicking outside
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="bg-white dark:bg-gray-800 rounded-lg max-w-4xl w-full max-h-[85vh] my-auto flex flex-col">
        {/* Header */}
        <div className="flex-shrink-0 p-6 border-b border-gray-200 dark:border-gray-700 flex justify-between items-center">
          <h2 className="text-xl font-semibold">{title}</h2>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Search Bar */}
        <div className="flex-shrink-0 p-4 border-b border-gray-200 dark:border-gray-700">
          <div className="space-y-2">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-5 h-5" />
              <input
                type="text"
                placeholder="Search by name, category, or tags..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 dark:bg-gray-700"
              />
            </div>
            <p className="text-xs text-gray-500 dark:text-gray-400 pl-2">
              Showing {filteredAssets.length} of {assets.length} assets
              {searchQuery && ` matching "${searchQuery}"`}
            </p>
          </div>
        </div>

        {/* Asset Grid */}
        <div className="flex-1 overflow-y-auto p-4 min-h-0">
          {loading && (
            <div className="flex justify-center items-center h-64">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
            </div>
          )}

          {error && (
            <div className="flex justify-center items-center h-64 text-red-500">
              <p>{error}</p>
            </div>
          )}

          {!loading && !error && filteredAssets.length === 0 && (
            <div className="flex justify-center items-center h-64 text-gray-500">
              <p>No assets found</p>
            </div>
          )}

          {!loading && !error && filteredAssets.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
              {filteredAssets.map((asset) => (
                <div
                  key={asset.id}
                  onClick={() => setSelectedAsset(asset)}
                  className={`relative cursor-pointer rounded-lg overflow-hidden border-2 transition-all ${
                    selectedAsset?.id === asset.id
                      ? 'border-blue-500 ring-2 ring-blue-500 ring-opacity-50'
                      : 'border-gray-200 dark:border-gray-600 hover:border-gray-300 dark:hover:border-gray-500'
                  }`}
                >
                  {/* Thumbnail */}
                  <div className="aspect-square bg-gray-100 dark:bg-gray-700 relative">
                    {asset.active_version?.thumbnail_url ? (
                      <img
                        src={asset.active_version.thumbnail_url}
                        alt={asset.name}
                        className="w-full h-full object-cover"
                      />
                    ) : asset.active_version?.url ? (
                      <img
                        src={asset.active_version.url}
                        alt={asset.name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center">
                        {getAssetIcon(asset.category)}
                      </div>
                    )}

                    {/* Selected Indicator */}
                    {selectedAsset?.id === asset.id && (
                      <div className="absolute top-2 right-2 bg-blue-500 text-white rounded-full p-1">
                        <Check className="w-4 h-4" />
                      </div>
                    )}

                    {/* Category Badge */}
                    <div className="absolute bottom-2 left-2 bg-black bg-opacity-60 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                      {getAssetIcon(asset.category)}
                      <span>{asset.category}</span>
                    </div>
                  </div>

                  {/* Asset Info */}
                  <div className="p-2 space-y-1">
                    <p className="text-sm font-medium truncate" title={asset.name}>
                      {asset.name}
                    </p>
                    {/* Tags */}
                    {asset.tags && asset.tags.length > 0 && (
                      <div className="flex flex-wrap gap-1">
                        {asset.tags.slice(0, 2).map((tag, index) => (
                          <span 
                            key={index}
                            className="text-xs bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 px-1.5 py-0.5 rounded"
                            title={tag}
                          >
                            {tag.length > 10 ? tag.substring(0, 10) + '...' : tag}
                          </span>
                        ))}
                        {asset.tags.length > 2 && (
                          <span className="text-xs text-gray-500 dark:text-gray-400">
                            +{asset.tags.length - 2}
                          </span>
                        )}
                      </div>
                    )}
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      {new Date(asset.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex-shrink-0 p-4 border-t border-gray-200 dark:border-gray-700 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleSelect}
            disabled={!selectedAsset}
            className={`px-4 py-2 rounded-lg transition-colors ${
              selectedAsset
                ? 'bg-blue-500 text-white hover:bg-blue-600'
                : 'bg-gray-200 text-gray-400 cursor-not-allowed'
            }`}
          >
            Select Asset
          </button>
        </div>
      </div>
    </div>
  );
}