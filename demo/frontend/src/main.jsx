import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import StudyApp from './StudyApp.jsx'
import { IS_STUDY } from './lib/study'

setTimeout(() => sessionStorage.removeItem('reloaded-for-update'), 10000)   // allow another update-reload later
createRoot(document.getElementById('root')).render(<StrictMode>{IS_STUDY ? <StudyApp /> : <App />}</StrictMode>)
