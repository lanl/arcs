import React, { useState, useRef, useEffect } from 'react';
import type { AppConfig} from '../App';
import FormField from './FormField';
import JSZip from "jszip";

interface StepProps {
  config: AppConfig;
  onConfigChange: (newConfig: Partial<AppConfig>) => void;
}

export const Step1_DataSource: React.FC<StepProps> = ({ config, onConfigChange }) => {
    const [file, setFile] = useState<File | null>(null);
    const [isUploading, setIsUploading] = useState(false);
    const [isZipping, setIsZipping] = useState(false); // State for zipping process
    const fileInputRef = useRef<HTMLInputElement>(null);
    const [availableCollections, setAvailableCollections] = useState<string[]>([]);
    const [isLoadingCollections, setIsLoadingCollections] = useState(false);
    const [collectionsError, setCollectionsError] = useState<string | null>(null);

    useEffect(() => {
        const fetchCollections = async () => {
            setIsLoadingCollections(true);
            setCollectionsError(null);
            try {
                const response = await fetch('http://localhost:8000/api/collections');
                if (!response.ok) throw new Error('Failed to fetch collections');
                const data = await response.json();
                const collections = Array.isArray(data.collections) ? data.collections : [];
                setAvailableCollections(collections);
            } catch (error) {
                console.error('Error fetching collections:', error);
                setCollectionsError('Unable to load existing collections.');
            } finally {
                setIsLoadingCollections(false);
            }
        };

        fetchCollections();
    }, []);

    const createZipFromFolder = async (files: FileList) => {
        if (files.length === 0) return;
        setIsZipping(true); // Start zipping feedback
        const zip = new JSZip();

        for (let i = 0; i < files.length; i++) {
            const file = files[i];
            // Use webkitRelativePath to maintain folder structure
            zip.file(file.webkitRelativePath, file);
        }

        const zipBlob = await zip.generateAsync({ type: "blob" });
        const zipFile = new File([zipBlob], "sources.zip", { type: "application/zip" });

        setFile(zipFile);
        setIsZipping(false); // End zipping feedback
    };

    const onDrop: React.DragEventHandler<HTMLDivElement> = (e) => {
        e.preventDefault();
        const items = e.dataTransfer.items;

        if (items) {
            const getAsEntry = (item: DataTransferItem) => item.webkitGetAsEntry();
            const entry = getAsEntry(items[0]);

            if (entry && entry.isDirectory) {
                // This is a more complex part of the DataTransfer API to handle dropped folders.
                // For simplicity, this example relies on the user dropping the files *from* a folder,
                // not the folder itself, which gives a FileList. If you need true folder drop,
                // a recursive directory reader function would be needed here.
                // The current createZipFromFolder will work if multiple files are dropped.
                createZipFromFolder(e.dataTransfer.files);
            } else {
                 createZipFromFolder(e.dataTransfer.files);
            }
        }
    };

    const handleFileUpload = async () => {
        if (!file || !config.dataSource.collection) {
            alert("Please provide a collection name and select a folder/file to upload.");
            return;
        }
        setIsUploading(true);
        const formData = new FormData();
        formData.append('file', file);
        formData.append('collection', config.dataSource.collection);
        formData.append('type', config.dataSource.reqs);

        try {
            const response = await fetch('http://localhost:8000/api/upload', {
                method: 'POST',
                body: formData,
            });
            if (!response.ok) throw new Error('File upload failed');
            alert('Folder uploaded successfully!');
            onConfigChange({ dataSource: { ...config.dataSource, fileUpload: true } });
            setAvailableCollections(prev => {
                const name = config.dataSource.collection;
                if (!name || prev.includes(name)) return prev;
                return [...prev, name].sort();
            });
            setFile(null);
        } catch (error) {
            onConfigChange({ dataSource: { ...config.dataSource, fileUpload: false } });
            console.error("Error uploading file:", error);
            alert("File upload failed. See console for details.");
        } finally {
            setIsUploading(false);
        }
    };

  return (
    <div className="bg-nord-panel border border-nord-border rounded-lg shadow-nord grid md:grid-cols-3 gap-x-8 gap-y-10 p-8">
      <div className="md:col-span-1">
        <h3 className="text-lg font-semibold text-nord-frost">Data & Requirements</h3>
        <p className="mt-2 text-sm text-nord-snow leading-6">Specify the collection for your data and upload all relevant source files by selecting a folder.</p>
      </div>
      <div className="md:col-span-2 space-y-8">
        <FormField label="Collection Name" description="The target collection for your data. This is a required field.">
          <div className="space-y-3">
            <div>
                <label className="block text-sm font-medium text-nord-snow mb-2">Select existing collection</label>
                {isLoadingCollections ? (
                    <p className="text-nord-snow text-sm">Loading collections...</p>
                ) : collectionsError ? (
                    <p className="text-sm text-red-400">{collectionsError}</p>
                ) : availableCollections.length > 0 ? (
                    <select
                        className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2 focus:ring-2 focus:ring-nord-aurora-blue focus:border-nord-aurora-blue outline-none"
                        value={availableCollections.includes(config.dataSource.collection) ? config.dataSource.collection : ''}
                        onChange={(e) => {
                            const selected = e.target.value;
                            if (selected === '') {
                                onConfigChange({ dataSource: { ...config.dataSource, collection: '', fileUpload: false } });
                                return;
                            }
                            onConfigChange({ dataSource: { ...config.dataSource, collection: selected, fileUpload: true } });
                        }}
                    >
                        <option value="">Choose an existing collection…</option>
                        {availableCollections.map((collectionName) => (
                            <option key={collectionName} value={collectionName}>{collectionName}</option>
                        ))}
                    </select>
                ) : (
                    <p className="text-nord-snow text-sm">No collections found yet.</p>
                )}
            </div>
            <div>
                <label className="block text-sm font-medium text-nord-snow mb-2">Or create a new collection</label>
                <input
                    type="text"
                    className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2 focus:ring-2 focus:ring-nord-aurora-blue focus:border-nord-aurora-blue outline-none"
                    value={config.dataSource.collection}
                    onChange={e => onConfigChange({dataSource:{...config.dataSource, collection: e.target.value, fileUpload: false }})}
                    placeholder="e.g., customer_data_q3"
                />
            </div>
          </div>
        </FormField>
        <FormField label="Requirements File Name" description="Optional: The name of an existing requirements file in the collection.">
           <input type="text" className="w-full bg-nord-bg border border-nord-border rounded-md px-3 py-2 focus:ring-2 focus:ring-nord-aurora-blue focus:border-nord-aurora-blue outline-none" value={config.dataSource.reqs} onChange={e => onConfigChange({dataSource:{ ...config.dataSource,"reqs": e.target.value }})} placeholder="e.g., v1_requirements.txt" />
        </FormField>
        <FormField label="Upload Source Folder" description="Select or drag and drop a folder containing your source code and data.">
            <div
              className="mt-2 flex flex-col items-center justify-center p-6 border-2 border-dashed border-nord-border rounded-md text-center"
              onDrop={onDrop}
              onDragOver={(e) => e.preventDefault()}
            >
                <p className="text-nord-snow mb-4">Drag & drop your folder here, or</p>
                <button type="button" onClick={() => fileInputRef.current?.click()} className="px-4 py-2 text-sm font-medium bg-nord-panel border border-nord-border text-nord-snow rounded-md hover:bg-nord-border transition-colors">
                    Browse Folder
                </button>
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={(e) => e.target.files && createZipFromFolder(e.target.files)}
                    webkitdirectory="true"
                    className="hidden"
                />
                {file && <span className="text-nord-snow text-sm mt-4">{file.name} (Ready to upload)</span>}
            </div>
             {file && (
                <button onClick={handleFileUpload} disabled={isZipping || isUploading} className="px-4 py-2 text-sm font-medium bg-nord-panel border border-nord-border text-nord-snow rounded-md hover:bg-nord-border transition-colors hover:opacity-90 transition-opacity disabled:opacity-50 disabled:cursor-not-allowed">
                    {isZipping ? 'Zipping Folder...' : isUploading ? 'Uploading...' : 'Upload Folder'}
                </button>
            )}
        </FormField>
      </div>
    </div>
  );
};
