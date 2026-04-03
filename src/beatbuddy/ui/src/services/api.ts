const API_BASE = 'http://localhost:8000';

export const api = {
  async listJobs() {
    const res = await fetch(`${API_BASE}/jobs`);
    return res.json();
  },
  
  async getJobStatus(jobId: string) {
    const res = await fetch(`${API_BASE}/jobs/${jobId}`);
    return res.json();
  },

  async createJob(file: File, params: any = {}) {
    const formData = new FormData();
    formData.append('file', file);
    
    const queryParams = new URLSearchParams(params).toString();
    const res = await fetch(`${API_BASE}/jobs?${queryParams}`, {
      method: 'POST',
      body: formData,
    });
    return res.json();
  }
};
