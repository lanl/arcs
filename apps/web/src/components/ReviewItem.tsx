const ReviewItem = ({ label, value }: { label: string; value: React.ReactNode }) => (
  <div>
    <h4 className="text-sm font-medium text-nord-snow">{label}</h4>
    <div className="mt-1 text-base text-nord-frost bg-nord-bg p-3 rounded-md border border-nord-border min-h-[42px] flex items-center">
      {value || <span className="text-nord-snow italic">Not provided</span>}
    </div>
  </div>
);

export default ReviewItem