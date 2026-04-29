const FormField = ({ label, description, children }: { label: string, description?: string, children: React.ReactNode }) => (
  <div>
    <label className="block text-sm font-medium text-nord-frost">{label}</label>
    {description && <p className="text-xs text-nord-snow mt-1 mb-2">{description}</p>}
    {children}
  </div>
);

export default FormField