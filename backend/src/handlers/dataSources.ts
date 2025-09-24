import { Router } from 'express';
import { S3 } from 'aws-sdk';
import { createLogger } from '../utils/logger';
import { validateRequest } from '../utils/validation';
import { DataSourceService } from '../services/DataSourceService';

const router = Router();
const logger = createLogger();
const dataSourceService = new DataSourceService();

// Get all data sources
router.get('/', async (req, res, next) => {
  try {
    const userId = req.user?.sub;
    const dataSources = await dataSourceService.getDataSources(userId);
    res.json(dataSources);
  } catch (error) {
    next(error);
  }
});

// Get FRED economic data
router.get('/fred/:seriesId', async (req, res, next) => {
  try {
    const { seriesId } = req.params;
    const { startDate, endDate } = req.query;
    
    const data = await dataSourceService.getFredData(
      seriesId,
      startDate as string,
      endDate as string
    );
    
    res.json(data);
  } catch (error) {
    next(error);
  }
});

// Upload CSV data
router.post('/upload', async (req, res, next) => {
  try {
    const { fileName, fileContent, metadata } = req.body;
    const userId = req.user?.sub;
    
    const result = await dataSourceService.uploadCsvData(
      userId,
      fileName,
      fileContent,
      metadata
    );
    
    res.json(result);
  } catch (error) {
    next(error);
  }
});

// Create custom data source connection
router.post('/connections', async (req, res, next) => {
  try {
    const { name, type, connectionString, credentials } = req.body;
    const userId = req.user?.sub;
    
    const connection = await dataSourceService.createConnection(
      userId,
      name,
      type,
      connectionString,
      credentials
    );
    
    res.json(connection);
  } catch (error) {
    next(error);
  }
});

// Test data source connection
router.post('/connections/:id/test', async (req, res, next) => {
  try {
    const { id } = req.params;
    const userId = req.user?.sub;
    
    const result = await dataSourceService.testConnection(userId, id);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

// Get data preview
router.get('/preview/:sourceId', async (req, res, next) => {
  try {
    const { sourceId } = req.params;
    const { limit = 100 } = req.query;
    const userId = req.user?.sub;
    
    const preview = await dataSourceService.getDataPreview(
      userId,
      sourceId,
      parseInt(limit as string)
    );
    
    res.json(preview);
  } catch (error) {
    next(error);
  }
});

// Delete data source
router.delete('/:id', async (req, res, next) => {
  try {
    const { id } = req.params;
    const userId = req.user?.sub;
    
    await dataSourceService.deleteDataSource(userId, id);
    res.json({ success: true });
  } catch (error) {
    next(error);
  }
});

export default router;